import re
import unittest
from pathlib import Path


DEPLOY_DIR = Path(__file__).resolve().parent
REPO_ROOT = DEPLOY_DIR.parent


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
        self.assertIn("chown -R algowiki:algowiki /app/storage /app/backend/media /app/backend/staticfiles", dockerfile)
        self.assertIn("\nUSER algowiki\n", dockerfile)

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


if __name__ == "__main__":
    unittest.main()
