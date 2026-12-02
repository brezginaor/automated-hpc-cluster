#!/usr/bin/env bash
set -euo pipefail

# Количество вычислительных узлов
if [[ $# -ne 1 || ! "$1" =~ ^[0-9]+$ || "$1" -lt 1 ]]; then
    echo "Использование: ./deploy.sh <число_workers>"
    exit 1
fi

COUNT="$1"
ROOT="$(cd "$(dirname "$0")" && pwd)"

# При первом подключении принимать новые SSH-ключи
# Изменения ранее известных ключей по-прежнему запрещены
export ANSIBLE_SSH_ARGS="-C -o ControlMaster=auto -o ControlPersist=60s -o StrictHostKeyChecking=accept-new"

# Запрашиваем пароль OpenStack, если он ещё не задан
if [[ -z "${OS_PASSWORD:-}" ]]; then
    read -rsp "Пароль OpenStack: " OS_PASSWORD
    echo
    export OS_PASSWORD
fi

echo "=== 1. Terraform ==="
cd "$ROOT/terraform"

PLAN="$(mktemp "$ROOT/terraform/.plan.XXXXXX")"
trap 'rm -f "$PLAN"' EXIT

terraform plan -input=false \
    -var="worker_count=$COUNT" \
    -out="$PLAN"

# Запрещаем удаление, замену и изменение существующих VM
terraform show -json "$PLAN" | python3 -c '
import json
import sys

plan = json.load(sys.stdin)
unsafe = [
    r for r in plan.get("resource_changes", [])
    if r["change"]["actions"] not in (
        ["no-op"], ["create"], ["read"]
    )
]

if unsafe:
    print("ОШИБКА: план содержит небезопасные изменения!")
    for r in unsafe:
        print(r["address"], r["change"]["actions"])
    sys.exit(1)
'

terraform apply -input=false "$PLAN"

# Сохраняем выбранное количество узлов
printf 'worker_count = %s\n' "$COUNT" > terraform.tfvars

echo "=== 2. Обнаружение узлов ==="
cd "$ROOT/ansible"
python3 generate_inventory.py

echo "=== 3. Ожидание готовности SSH ==="
READY=false

for attempt in {1..30}; do
    if ansible -i inventory.auto.ini workers -m ping -o >/dev/null 2>&1; then
        READY=true
        break
    fi
    sleep 10
done

if [[ "$READY" != true ]]; then
    echo "Не все вычислительные узлы доступны по SSH"
    exit 1
fi

echo "=== 4. Установка Slurm ==="
ansible-playbook -i inventory.auto.ini install_worker.yml

echo "=== 5. Настройка сети ==="
ansible-playbook -i inventory.auto.ini configure_hosts.yml

echo "=== 6. Настройка MUNGE ==="
ansible-playbook -i inventory.auto.ini configure_munge.yml

echo "=== 7. Настройка Slurm ==="
ansible-playbook -i inventory.auto.ini configure_cluster.yml

echo "=== 8. Проверка кластера ==="
sinfo -N -l

echo "=== Развёртывание завершено ==="
