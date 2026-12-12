variable "kubeconfig_path" {
  description = "A klaszter kubeconfig fájlja."
  type        = string
  default     = "~/.kube/config"
}

variable "kube_context" {
  description = "A használt kubeconfig context (kind esetén pl. kind-lovaspont)."
  type        = string
  default     = "kind-lovaspont"
}

variable "repo_url" {
  description = "A Git repository URL-je, amelyet az Argo CD klónoz."
  type        = string
  default     = "git://git.gitops-system.svc.cluster.local/lovaspont.git"
}
