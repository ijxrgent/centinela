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
  description = "Sitios que vigila Centinela"
  type = list(object({
    nombre = string
    url    = string
  }))
  default = [
    {
      nombre = "Villa Afghan – Clínica Veterinaria"
      url    = "https://dz9ogl1eck6q1.cloudfront.net/"
    },
    {
      nombre = "GitHub"
      url    = "https://github.com"
    },
  ]
}

variable "python_runtime" {
  description = "Runtime de Python para las Lambdas"
  type        = string
  default     = "python3.15"
}

variable "umbral_alerta" {
  description = "Fallos seguidos necesarios para confirmar una caída"
  type        = number
  default     = 3
}