locals {
  staging_namespace = "lovaspont-staging"
  prod_namespace    = "lovaspont-prod"
  repository_root   = "${path.module}/../.."
}

resource "kubernetes_namespace_v1" "staging" {
  metadata {
    name = local.staging_namespace
    labels = {
      "app.kubernetes.io/part-of" = "lovaspont"
      environment                 = "staging"
      "managed-by"                = "terraform"
    }
  }
}

resource "kubernetes_namespace_v1" "prod" {
  metadata {
    name = local.prod_namespace
    labels = {
      "app.kubernetes.io/part-of" = "lovaspont"
      environment                 = "production"
      "managed-by"                = "terraform"
    }
  }
}

resource "kubernetes_manifest" "argocd_project" {
  manifest = yamldecode(
    replace(
      file("${local.repository_root}/deploy/argocd/project.yaml"),
      "REPO_URL_PLACEHOLDER",
      var.repo_url
    )
  )
}

resource "kubernetes_manifest" "argocd_application_staging" {
  manifest = yamldecode(
    replace(
      file("${local.repository_root}/deploy/argocd/app-staging.yaml"),
      "REPO_URL_PLACEHOLDER",
      var.repo_url
    )
  )

  depends_on = [
    kubernetes_namespace_v1.staging,
    kubernetes_manifest.argocd_project,
  ]
}

resource "kubernetes_manifest" "argocd_application_prod" {
  manifest = yamldecode(
    replace(
      file("${local.repository_root}/deploy/argocd/app-prod.yaml"),
      "REPO_URL_PLACEHOLDER",
      var.repo_url
    )
  )

  depends_on = [
    kubernetes_namespace_v1.prod,
    kubernetes_manifest.argocd_project,
  ]
}
