import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


DEPLOY_DIR = Path(__file__).resolve().parent
REPO_ROOT = DEPLOY_DIR.parent


def _find_bash() -> str | None:
    for candidate in (
        shutil.which("bash"),
        r"C:\Program Files\Git\bin\bash.exe",
    ):
        if candidate and Path(candidate).is_file():
            # Avoid broken WSL shim on Windows when Git Bash is available.
            if candidate.lower().endswith(r"\system32\bash.exe"):
                continue
            return candidate
    return None


class InfraSecurityBaselineTests(unittest.TestCase):
    def test_nginx_cdn_client_ip_patterns_require_trusted_cdn_and_strict_ipv6(self):
        conf = (DEPLOY_DIR / "nginx.algowiki.conf").read_text(encoding="utf-8")
        self.assertIn("geo $remote_addr $algowiki_trusted_cdn {", conf)
        self.assertIn('map "$algowiki_trusted_cdn:$http_ali_cdn_real_ip" $algowiki_cdn_client_ip {', conf)

        patterns = re.findall(r'"~([^"]+)"\s+\$http_ali_cdn_real_ip;', conf)
        self.assertEqual(len(patterns), 2, "Expected IPv4 and IPv6 validation regexes")
        ipv4_re, ipv6_re = (re.compile(pattern) for pattern in patterns)

        # Trusted CDN IPv4/IPv6 values pass.
        for valid_v4 in ("1:203.0.113.10", "1:0.0.0.0", "1:255.255.255.255"):
            self.assertIsNotNone(ipv4_re.match(valid_v4), valid_v4)
        for valid_v6 in (
            "1:2001:db8::1",
            "1:2001:0db8:85a3:0000:0000:8a2e:0370:7334",
            "1:fe80::",
            "1:::1",
            "1:2408:8207:1925:2a10::a:b",
        ):
            self.assertIsNotNone(ipv6_re.match(valid_v6), valid_v6)

        # Untrusted peer (0:...) can NEVER spoof Ali-Cdn-Real-Ip.
        for spoofed in ("0:203.0.113.10", "0:2001:db8::1", "0:::1"):
            self.assertIsNone(ipv4_re.match(spoofed), spoofed)
            self.assertIsNone(ipv6_re.match(spoofed), spoofed)

        # Malformed or overly loose IPv6 inputs must be rejected.
        for invalid in (
            "1:deadbeef",
            "1:cafe",
            "1:::::",
            "1:::",
            "1:12345::1",
            "1:1:2:3:4:5:6:7:8:9",
            "1:2001:db8::1::2",
            "1:203.0.113.999",
            "1:203.0.113.10, 1.2.3.4",
        ):
            self.assertIsNone(ipv4_re.match(invalid), invalid)
            self.assertIsNone(ipv6_re.match(invalid), invalid)

    def test_nginx_production_and_test_configs_hardened_without_zone_collisions(self):
        prod = (DEPLOY_DIR / "nginx.algowiki.conf").read_text(encoding="utf-8")
        test = (DEPLOY_DIR / "nginx.test.algowiki.conf").read_text(encoding="utf-8")

        self.assertIn("listen 80 default_server;", prod)
        self.assertIn("return 444;", prod)
        self.assertIn("listen 443 ssl http2 default_server;", prod)
        self.assertIn("ssl_reject_handshake on;", prod)
        self.assertIn(
            'add_header Strict-Transport-Security "max-age=31536000; includeSubDomains; preload" always;',
            prod,
        )

        for label, content in (("prod", prod), ("test", test)):
            self.assertIn("server_tokens off;", content, label)
            self.assertIn("limit_conn_zone", content, label)
            self.assertIn("limit_conn ", content, label)
            self.assertIn("client_header_timeout ", content, label)
            self.assertIn("client_body_timeout ", content, label)
            self.assertIn("send_timeout ", content, label)
            self.assertIn("keepalive_timeout ", content, label)
            self.assertIn("location ^~ /admin/ {", content, label)
            self.assertIn("deny all;", content, label)
            self.assertIn("location ^~ /api/auth/ {", content, label)
            self.assertIn("location = /api/assistant/chat/ {", content, label)
            self.assertIn("location ~ ^/api/mcp/?$ {", content, label)
            self.assertIn("location ^~ /api/uploads/ {", content, label)
            self.assertIn("location ^~ /api/real-name-verifications/ {", content, label)
            self.assertIn("moments", content, label)
            self.assertIn("pulse", content, label)
            self.assertIn("Permissions-Policy", content, label)
            self.assertIn("Content-Security-Policy-Report-Only", content, label)

        prod_zones = set(re.findall(r"zone=([A-Za-z0-9_]+):", prod))
        test_zones = set(re.findall(r"zone=([A-Za-z0-9_]+):", test))
        self.assertTrue(prod_zones)
        self.assertTrue(test_zones)
        self.assertFalse(
            prod_zones & test_zones,
            f"Shared Nginx zone names would fail nginx -t when co-hosted: {prod_zones & test_zones}",
        )

    def test_dockerfile_and_compose_enforce_non_root_redis_auth_and_isolation(self):
        dockerfile = (REPO_ROOT / "Dockerfile").read_text(encoding="utf-8")
        compose = (REPO_ROOT / "docker-compose.server.yml").read_text(encoding="utf-8")

        self.assertIn("useradd --uid 10001 --gid 10001", dockerfile)
        self.assertIn("chown -R algowiki:algowiki /app/storage /app/backend/media", dockerfile)
        self.assertIn(
            "COPY --link --from=django-static --chown=10001:10001 /app/backend/staticfiles/ /app/backend/staticfiles/",
            dockerfile,
        )
        self.assertIn("\nUSER algowiki\n", dockerfile)
        collector, runtime = dockerfile.split("FROM python-base AS runtime", 1)
        self.assertIn("/app/backend/staticfiles /app/backend/media\nUSER algowiki\n", collector)
        self.assertLess(collector.index("USER algowiki"), collector.index("python manage.py collectstatic"))
        self.assertIn("\nUSER algowiki\n", runtime)
        runtime_checks = runtime.split("\nUSER algowiki\n", 1)[1]
        for directory in ("/app/storage/logs", "/app/backend/media", "/app/backend/staticfiles"):
            self.assertIn(f"test -w {directory}", runtime_checks)
        for filename in ("/app/backend/manage.py", "/app/frontend/dist/index.html"):
            self.assertIn(f"test ! -w {filename}", runtime_checks)
        self.assertIn("test -x /app/deploy/docker-entrypoint.sh", runtime_checks)

        self.assertIn("--requirepass", compose)
        self.assertIn("REDISCLI_AUTH:", compose)
        self.assertIn("REDIS_PASSWORD:?REDIS_PASSWORD must be set", compose)
        self.assertIn("backend_internal:", compose)
        self.assertIn("internal: true", compose)
        self.assertIn("read_only: true", compose)
        self.assertIn("cap_drop:", compose)
        self.assertIn("MYSQL_PWD=", compose)
        self.assertNotIn("-p$${MYSQL_ROOT_PASSWORD}", compose)
        for forbidden in (
            "SECURE_SSL_REDIRECT: ${SECURE_SSL_REDIRECT:-0}",
            "SECURE_HSTS_SECONDS: ${SECURE_HSTS_SECONDS:-0}",
            "SESSION_COOKIE_SECURE: ${SESSION_COOKIE_SECURE:-0}",
            "CSRF_COOKIE_SECURE: ${CSRF_COOKIE_SECURE:-0}",
        ):
            self.assertNotIn(forbidden, compose)

    def test_deploy_scripts_env_permissions_locks_and_ci_workflow(self):
        for script_name in (
            "server-update-from-registry.sh",
            "server-update-from-archive.sh",
            "server-prepare-test-env.sh",
        ):
            text = (DEPLOY_DIR / script_name).read_text(encoding="utf-8")
            self.assertIn("umask 077", text, script_name)
            self.assertIn("install -m 0600", text, script_name)

        installer = (DEPLOY_DIR / "server-install-ci-deploy.sh").read_text(encoding="utf-8")
        self.assertEqual(installer.count("! -name '.env*'"), 3)
        self.assertIn("ensure_redis_auth_env", installer)

        for lock_file_user in (
            "server-ci-deploy.sh",
            "server-db-backup.sh",
            "cron.algowiki.example",
        ):
            text = (DEPLOY_DIR / lock_file_user).read_text(encoding="utf-8")
            self.assertNotIn("/run/lock/", text, lock_file_user)
            self.assertNotIn("/tmp/algowiki-", text, lock_file_user)
            self.assertIn("/run/algowiki", text, lock_file_user)

        manage = (DEPLOY_DIR / "server-manage.sh").read_text(encoding="utf-8")
        self.assertNotIn("sh -lc", manage)
        self.assertIn('"${command_args[@]}"', manage)

        gunicorn_unit = (DEPLOY_DIR / "gunicorn.service.example").read_text(encoding="utf-8")
        self.assertIn("--bind 127.0.0.1:8001", gunicorn_unit)
        self.assertNotIn("0.0.0.0:8001", gunicorn_unit)

        workflow = (REPO_ROOT / ".github" / "workflows" / "ci-delivery.yml").read_text(
            encoding="utf-8"
        )
        checkout_count = workflow.count("uses: actions/checkout@")
        self.assertGreaterEqual(checkout_count, 6)
        self.assertEqual(workflow.count("persist-credentials: false"), checkout_count)
        self.assertIn("concurrency:", workflow)
        self.assertIn("cancel-in-progress: ${{ github.event_name == 'pull_request' }}", workflow)
        self.assertIn("scope=pr", workflow)
        self.assertIn("scope=test", workflow)

        # Verify volume & log ownership migration for non-root UID 10001 upgrades.
        ci_deploy = (DEPLOY_DIR / "server-ci-deploy.sh").read_text(encoding="utf-8")
        self.assertIn("ensure_runtime_permissions", ci_deploy)
        self.assertIn("10001:10001", ci_deploy)
        self.assertIn("10001:adm", ci_deploy)
        self.assertIn("ensure_docker_volume_ownership", installer)
        self.assertIn("10001:10001", installer)

        # Verify location = /admin proxies when allow-listed (no 404, no rewrite-phase bypass).
        for conf_name in ("nginx.algowiki.conf", "nginx.test.algowiki.conf"):
            conf = (DEPLOY_DIR / conf_name).read_text(encoding="utf-8")
            match = re.search(r"location = /admin \{([^}]*)\}", conf, re.S)
            self.assertIsNotNone(match, conf_name)
            block = match.group(1)
            self.assertIn("deny all;", block, conf_name)
            self.assertIn("proxy_pass http://127.0.0.1:", block, conf_name)
            self.assertNotIn("return 301", block, conf_name)

    def test_upgraded_legacy_env_places_redis_password_before_redis_url_and_expands(self):
        bash = _find_bash()
        if not bash:
            self.skipTest("bash not available for shell integration test")

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            legacy_test_env = tmp_path / ".env.test"
            legacy_test_env.write_text(
                "\n".join(
                    [
                        "COMPOSE_PROJECT_NAME=algowiki_test",
                        "REDIS_URL=redis://redis:6379/1",
                        "DB_HOST=127.0.0.1",
                        "DB_USER=testuser",
                        "DB_PASSWORD=testpass",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )

            prep_script = DEPLOY_DIR / "server-prepare-test-env.sh"
            template_env = DEPLOY_DIR / "env.test.example"
            subprocess.run(
                [
                    bash,
                    prep_script.as_posix(),
                    "--template-env",
                    template_env.as_posix(),
                    "--test-env",
                    legacy_test_env.as_posix(),
                    "--skip-network",
                ],
                check=True,
                capture_output=True,
                text=True,
                cwd=str(REPO_ROOT),
            )

            lines = legacy_test_env.read_text(encoding="utf-8").splitlines()
            pass_indices = [i for i, l in enumerate(lines) if l.startswith("REDIS_PASSWORD=")]
            url_indices = [i for i, l in enumerate(lines) if l.startswith("REDIS_URL=")]
            self.assertEqual(len(pass_indices), 1, lines)
            self.assertEqual(len(url_indices), 1, lines)
            self.assertLess(pass_indices[0], url_indices[0], lines)
            self.assertEqual(
                lines[url_indices[0]],
                "REDIS_URL=redis://:${REDIS_PASSWORD}@redis:6379/1",
            )

            # Verify two-pass export_compose_env expands REDIS_URL even if REDIS_PASSWORD is at EOF.
            out_of_order_env = tmp_path / ".env.out_of_order"
            out_of_order_env.write_text(
                "\n".join(
                    [
                        "REDIS_URL=redis://:${REDIS_PASSWORD}@redis:6379/0",
                        "OTHER_VAR=hello",
                        "REDIS_PASSWORD=sec&ret\\pass#42",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            for script_name in (
                "server-compose-up.sh",
                "server-verify.sh",
                "export-local-db.sh",
            ):
                script_src = (DEPLOY_DIR / script_name).read_text(encoding="utf-8")
                func_match = re.search(
                    r"export_compose_env\(\)\s*\{.*?\n\}", script_src, re.S
                )
                self.assertIsNotNone(func_match, script_name)
                probe = (
                    "set -euo pipefail\n"
                    + func_match.group(0)
                    + f'\nexport_compose_env "{out_of_order_env.as_posix()}"\n'
                    + 'printf "%s" "$REDIS_URL"\n'
                )
                result = subprocess.run(
                    [bash, "-s"],
                    input=probe,
                    check=True,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(
                    result.stdout,
                    "redis://:sec&ret\\pass#42@redis:6379/0",
                    script_name,
                )

            # Verify server-install-ci-deploy.sh ensure_redis_auth_env places REDIS_PASSWORD before REDIS_URL.
            installer_src = (DEPLOY_DIR / "server-install-ci-deploy.sh").read_text(
                encoding="utf-8"
            )
            gen_match = re.search(
                r"generate_secret_hex\(\)\s*\{.*?\n\}", installer_src, re.S
            )
            ensure_match = re.search(
                r"ensure_redis_auth_env\(\)\s*\{.*?\n\}", installer_src, re.S
            )
            self.assertIsNotNone(gen_match)
            self.assertIsNotNone(ensure_match)
            legacy_prod_env = tmp_path / ".env.production"
            legacy_prod_env.write_text(
                "APP_PORT=8001\nREDIS_URL=redis://redis:6379/0\nDB_NAME=algowiki\n",
                encoding="utf-8",
            )
            # Strip chown root:root when running unprivileged in unit tests.
            ensure_fn = ensure_match.group(0).replace("chown root:root", "true")
            probe = (
                "set -euo pipefail\n"
                + gen_match.group(0)
                + "\n"
                + ensure_fn
                + f'\nensure_redis_auth_env "{legacy_prod_env.as_posix()}" 0\n'
            )
            subprocess.run([bash, "-s"], input=probe, check=True, capture_output=True, text=True)
            prod_lines = legacy_prod_env.read_text(encoding="utf-8").splitlines()
            p_idx = [i for i, l in enumerate(prod_lines) if l.startswith("REDIS_PASSWORD=")]
            u_idx = [i for i, l in enumerate(prod_lines) if l.startswith("REDIS_URL=")]
            self.assertEqual(len(p_idx), 1, prod_lines)
            self.assertEqual(len(u_idx), 1, prod_lines)
            self.assertLess(p_idx[0], u_idx[0], prod_lines)
            self.assertRegex(prod_lines[p_idx[0]], r"^REDIS_PASSWORD=[0-9a-f]{48}$")
            self.assertEqual(
                prod_lines[u_idx[0]],
                "REDIS_URL=redis://:${REDIS_PASSWORD}@redis:6379/0",
            )

            # Verify live docker compose interpolation on upgraded env if docker is available.
            if shutil.which("docker"):
                env_copy = dict(
                    **__import__("os").environ,
                    APP_ENV_FILE=legacy_prod_env.as_posix(),
                )
                compose_res = subprocess.run(
                    [
                        "docker",
                        "compose",
                        "--env-file",
                        str(legacy_prod_env),
                        "-f",
                        str(REPO_ROOT / "docker-compose.server.yml"),
                        "config",
                    ],
                    capture_output=True,
                    text=True,
                    env=env_copy,
                    cwd=str(REPO_ROOT),
                )
                self.assertEqual(compose_res.returncode, 0, compose_res.stderr)
                expected_pw = prod_lines[p_idx[0]].split("=", 1)[1]
                self.assertIn(f"REDISCLI_AUTH: {expected_pw}", compose_res.stdout)
                self.assertIn(
                    f"REDIS_URL: redis://:{expected_pw}@redis:6379/0",
                    compose_res.stdout,
                )


if __name__ == "__main__":
    unittest.main()
