#!/usr/bin/env bash
# Generates the keypair Ansible uses to reach the simulated target-host containers.
# Dev/demo only: one shared key for the whole fleet. A real fleet manager would
# provision per-device keys (or certs) via a secrets backend, not bake one key into an image.
set -euo pipefail

KEY_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/ansible/keys"
KEY_PATH="${KEY_DIR}/id_rsa"

if [[ -f "${KEY_PATH}" ]]; then
  echo "Key already exists at ${KEY_PATH}, skipping."
  exit 0
fi

mkdir -p "${KEY_DIR}"
ssh-keygen -t ed25519 -f "${KEY_PATH}" -N "" -C "fleet-manager-ansible"
chmod 600 "${KEY_PATH}"
chmod 644 "${KEY_PATH}.pub"

echo "Generated ${KEY_PATH} / ${KEY_PATH}.pub"
