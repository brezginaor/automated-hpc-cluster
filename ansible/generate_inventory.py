import json
import os
import socket
import subprocess
from pathlib import Path

base = Path(__file__).resolve().parent
terraform_dir = base.parent / "terraform"

# Имя управляющего узла
controller_name = os.environ.get(
    "HPC_CONTROLLER_NAME",
    socket.gethostname().split(".")[0],
)

# Приватный SSH-ключ
ssh_key = Path(
    os.environ.get(
        "ANSIBLE_PRIVATE_KEY",
        str(Path.home() / ".ssh/cloud-hpc-ansible"),
    )
).expanduser()

if not ssh_key.is_file():
    raise SystemExit(f"SSH private key not found: {ssh_key}")

# Получаем состояние Terraform
result = subprocess.check_output(
    ["terraform", "show", "-json"],
    cwd=terraform_dir,
    text=True,
)
state = json.loads(result)

root_module = state.get("values", {}).get("root_module")

if root_module is None:
    raise SystemExit("Terraform state is empty or unavailable")


def collect_resources(module):
    yield from module.get("resources", [])
    for child in module.get("child_modules", []):
        yield from collect_resources(child)


workers = []

for resource in collect_resources(root_module):
    if (
        resource["type"] != "openstack_compute_instance_v2"
        or resource["name"] != "worker"
    ):
        continue

    vm = resource["values"]
    name = vm["name"]

    ip = vm.get("access_ip_v4")

    if not ip:
        for network in vm.get("network", []):
            ip = network.get("fixed_ip_v4")
            if ip:
                break

    if not ip:
        raise SystemExit(f"IP address not found for {name}")

    workers.append((name, ip))


workers.sort()

if not workers:
    raise SystemExit("No compute workers found in Terraform state")

lines = [
    "[controller]",
    f"{controller_name} ansible_connection=local "
    "ansible_python_interpreter=/usr/bin/python3",
    "",
    "[workers]",
]

for name, ip in workers:
    lines.append(
        f"{name} ansible_host={ip} "
        "ansible_user=ubuntu "
        f"ansible_ssh_private_key_file={ssh_key} "
        "ansible_python_interpreter=/usr/bin/python3"
    )
    print(f"Обнаружен узел: {name} ({ip})")

inventory = base / "inventory.auto.ini"
inventory.write_text("\n".join(lines) + "\n")

print(f"Inventory создан: {inventory}")
