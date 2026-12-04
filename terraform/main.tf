
terraform {
  required_providers {
    openstack = {
      source  = "terraform-provider-openstack/openstack"
      version = "~> 3.0"
    }
  }
}

provider "openstack" {
  cloud = "openstack"
}

variable "network_name" {
  type    = string
  default = "student-net"
}

variable "worker_count" {
  type    = number
  default = 1
}

variable "worker_flavors" {
  type    = list(string)
  default = []
}

variable "ansible_public_key_path" {
  description = "Path to Ansible public SSH key"
  type        = string
  default     = "~/.ssh/cloud-hpc-ansible.pub"
}

resource "openstack_compute_instance_v2" "worker" {
  user_data = templatefile("${path.module}/worker-cloud-init.yaml.tftpl", {
    ansible_public_key = trimspace(file(pathexpand(var.ansible_public_key_path)))
  })

  lifecycle {
    ignore_changes = [user_data]
  }
  count = var.worker_count

  name        = "brezgina-worker-${count.index + 1}"
  image_name  = "ubuntu-24.04"
  flavor_name = try(var.worker_flavors[count.index], "m1.small")
  key_pair    = "brezgina-key"

  network {
    name = var.network_name
  }
}
