output "staging_namespace" {
  value = kubernetes_namespace_v1.staging.metadata[0].name
}

output "prod_namespace" {
  value = kubernetes_namespace_v1.prod.metadata[0].name
}

output "argocd_applications" {
  value = [
    kubernetes_manifest.argocd_application_staging.manifest.metadata.name,
    kubernetes_manifest.argocd_application_prod.manifest.metadata.name,
  ]
}
