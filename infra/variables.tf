variable "region" {
  description = "Región de AWS donde vive Centinela"
  type        = string
  default     = "us-east-2"
}

variable "correo_alertas" {
  description = "Correo que recibe las alertas de Centinela"
  type        = string
}

variable "sitios" {
  description = "URLs que vigila centinela"
  type        = list(string)
  default = [
    "https://dz9ogl1eck6q1.cloudfront.net/",
    "https://github.com",
  ]
}

variable "python_runtime" {
  description = "Runtime de Python para las Lambdas"
  type        = string
  default     = "python3.15"
}