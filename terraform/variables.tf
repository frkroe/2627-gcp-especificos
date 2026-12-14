variable "project_id" {
  description = "The project EDEM gave you, e.g. edem-p17"
  type        = string
}

variable "region" {
  description = "Region for every resource"
  type        = string
  default     = "europe-southwest1"
}

variable "alias" {
  description = "Your alias, used in the owner label"
  type        = string
}

variable "env" {
  description = "Environment label"
  type        = string
  default     = "dev"
}

variable "guard_image" {
  description = "Container image of inventory-guard, built in Lab 5.1"
  type        = string
}
