variable "ubuntu_image_url" {
  type        = string
  description = "Official Ubuntu 24.04 ARM64 Raspberry Pi image (.img.xz)."
  default     = "https://cdimage.ubuntu.com/releases/24.04/release/ubuntu-24.04.4-preinstalled-server-arm64+raspi.img.xz"
}

variable "ubuntu_checksums_url" {
  type        = string
  description = "SHA256SUMS file for the selected Ubuntu release image."
  default     = "https://cdimage.ubuntu.com/releases/24.04/release/SHA256SUMS"
}

variable "image_size_gib" {
  type        = number
  description = "Expanded raw image size in GiB before ROS installation."
  default     = 16

  validation {
    condition     = var.image_size_gib >= 16 && floor(var.image_size_gib) == var.image_size_gib
    error_message = "Image size must be a whole number of GiB and at least 16 GiB."
  }
}

variable "output_image" {
  type        = string
  description = "Output path for the compressed, flashable image."
  default     = "output/myagv-classic-ros-2-ubuntu-24.04-arm64.img.xz"
}

variable "project_repository_url" {
  type        = string
  description = "Git repository to clone into the image."
  default     = "https://github.com/Lucas-vdr-Horst/MYAGV-Classic-ROS-2.git"
}

variable "project_repository_ref" {
  type        = string
  description = "Branch or tag of the project repository to clone."
  default     = "main"
}

source "file" "raspberry_pi" {
  content = "This placeholder is replaced by build-image.sh."
}

build {
  name = "myagv-classic-ros-2-raspberry-pi"

  source "source.file.raspberry_pi" {
    target = startswith(var.output_image, "/") ? var.output_image : abspath("${path.root}/${var.output_image}")
  }

  provisioner "shell-local" {
    command = "sudo --preserve-env=UBUNTU_IMAGE_URL,UBUNTU_CHECKSUMS_URL,IMAGE_SIZE_GIB,OUTPUT_IMAGE,PROJECT_REPOSITORY_URL,PROJECT_REPOSITORY_REF bash '${path.root}/build-image.sh'"

    environment_vars = [
      "UBUNTU_IMAGE_URL=${var.ubuntu_image_url}",
      "UBUNTU_CHECKSUMS_URL=${var.ubuntu_checksums_url}",
      "IMAGE_SIZE_GIB=${var.image_size_gib}",
      "OUTPUT_IMAGE=${var.output_image}",
      "PROJECT_REPOSITORY_URL=${var.project_repository_url}",
      "PROJECT_REPOSITORY_REF=${var.project_repository_ref}",
    ]
  }
}
