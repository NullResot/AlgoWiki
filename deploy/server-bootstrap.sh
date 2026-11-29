#!/usr/bin/env bash
set -euo pipefail

if [[ "${EUID}" -ne 0 ]]; then
  echo "Run this script as root." >&2
  exit 1
fi

SWAP_MB="${SWAP_MB:-2048}"
CONFIGURE_UFW="${CONFIGURE_UFW:-1}"
INSTALL_NGINX="${INSTALL_NGINX:-0}"
HARDEN_SSH="${HARDEN_SSH:-0}"

apt-get update
apt-get install -y ca-certificates curl gnupg lsb-release ufw default-mysql-client logrotate fail2ban unattended-upgrades

install -m 0755 -d /etc/apt/keyrings

if [[ ! -f /etc/apt/keyrings/docker.gpg ]]; then
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg | gpg --dearmor -o /etc/apt/keyrings/docker.gpg
  chmod a+r /etc/apt/keyrings/docker.gpg
fi

arch="$(dpkg --print-architecture)"
codename="$(. /etc/os-release && echo "${VERSION_CODENAME}")"
cat >/etc/apt/sources.list.d/docker.list <<EOF
deb [arch=${arch} signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu ${codename} stable
EOF

if ! apt-get update || ! apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin; then
  rm -f /etc/apt/sources.list.d/docker.list
  apt-get update
  if ! apt-get install -y docker.io docker-compose; then
    apt-get install -y docker.io
  fi

  if ! docker compose version >/dev/null 2>&1 && command -v docker-compose >/dev/null 2>&1; then
    cat >/usr/local/bin/docker <<'EOF'
#!/usr/bin/env bash
set -euo pipefail

if [[ "${1:-}" == "compose" ]]; then
  shift
  exec docker-compose "$@"
fi

exec /usr/bin/docker "$@"
EOF
    chmod 0755 /usr/local/bin/docker
  fi
fi

systemctl enable --now docker

if [[ "${INSTALL_NGINX}" == "1" ]]; then
  apt-get install -y nginx
  systemctl enable --now nginx
fi

if [[ "${SWAP_MB}" -gt 0 ]] && ! swapon --show --noheadings | grep -q "/swapfile"; then
  if ! fallocate -l "${SWAP_MB}M" /swapfile 2>/dev/null; then
    dd if=/dev/zero of=/swapfile bs=1M count="${SWAP_MB}" status=progress
  fi
  chmod 600 /swapfile
  mkswap /swapfile
  swapon /swapfile
  if ! grep -q "^/swapfile " /etc/fstab; then
    echo "/swapfile none swap sw 0 0" >>/etc/fstab
  fi
fi

if [[ "${CONFIGURE_UFW}" == "1" ]]; then
  ufw default deny incoming
  ufw default allow outgoing
  ufw allow 22/tcp
  ufw allow 80/tcp
  ufw allow 443/tcp
  ufw --force enable
fi

cat >/etc/apt/apt.conf.d/20auto-upgrades <<'EOF'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
EOF
systemctl enable --now unattended-upgrades

install -d -o root -g root -m 0755 /etc/fail2ban/jail.d
if [[ ! -f /etc/fail2ban/jail.d/algowiki-sshd.local ]]; then
  cat >/etc/fail2ban/jail.d/algowiki-sshd.local <<'EOF'
[sshd]
enabled = true
maxretry = 5
findtime = 10m
bantime = 1h
EOF
fi
systemctl enable --now fail2ban

if [[ "${HARDEN_SSH}" == "1" ]]; then
  has_authorized_keys=0
  for key_file in /root/.ssh/authorized_keys /home/*/.ssh/authorized_keys; do
    if [[ -s "${key_file}" ]]; then
      has_authorized_keys=1
      break
    fi
  done
  if [[ "${has_authorized_keys}" -ne 1 ]]; then
    echo "Refusing HARDEN_SSH=1: no non-empty authorized_keys file found (would lock out SSH)." >&2
    exit 1
  fi
  install -d -o root -g root -m 0755 /etc/ssh/sshd_config.d
  cat >/etc/ssh/sshd_config.d/99-algowiki-hardening.conf <<'EOF'
PubkeyAuthentication yes
PasswordAuthentication no
KbdInteractiveAuthentication no
ChallengeResponseAuthentication no
PermitRootLogin prohibit-password
EOF
  chmod 0644 /etc/ssh/sshd_config.d/99-algowiki-hardening.conf
  sshd -t
  systemctl reload ssh || systemctl reload sshd
  echo "Applied SSH key-only hardening drop-in (/etc/ssh/sshd_config.d/99-algowiki-hardening.conf)."
else
  echo "SSH hardening notice: once SSH key login is verified, rerun with HARDEN_SSH=1 or configure"
  echo "  /etc/ssh/sshd_config.d/99-algowiki-hardening.conf (PasswordAuthentication no, PermitRootLogin prohibit-password)."
  if command -v sshd >/dev/null 2>&1; then
    sshd -T 2>/dev/null | grep -E '^(passwordauthentication|permitrootlogin|pubkeyauthentication) ' || true
  fi
fi

docker --version
if docker compose version >/dev/null 2>&1; then
  docker compose version
elif command -v docker-compose >/dev/null 2>&1; then
  docker-compose version
else
  echo "docker compose not available"
fi
free -h
swapon --show
