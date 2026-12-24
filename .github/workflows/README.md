# Workflows de GitHub Actions

`ci.yml` es el único punto de entrada en push, PR y tags. Llama a los demás, así que ninguna etapa se ejecuta dos veces.

| Archivo | Qué hace | Cuándo |
|---------|----------|--------|
| [ci.yml](./ci.yml) | Orquesta las etapas | push a `main`, `develop` y `staging`; PR a `main` y `develop`; tags; manual |
| [lint-test.yml](./lint-test.yml) | ruff, `pip check` y los scripts de `tests/` | desde `ci.yml`; manual |
| [security-scan.yml](./security-scan.yml) | gitleaks, pip-audit y Trivy | desde `ci.yml`; lunes 03:00 UTC; manual |
| [build-push.yml](./build-push.yml) | Imagen amd64/arm64 a GHCR y, en tags, a Docker Hub | desde `ci.yml`, solo en `main` y tags |
| [release.yml](./release.yml) | GitHub Release con notas automáticas | desde `ci.yml`, solo en tags |

```
lint-test ─────┐
               ├─→ build-push (main y tags) ─→ release (tags)
security-scan ─┘
```

gitleaks bloquea la publicación. pip-audit y Trivy son informativos: para que bloqueen, quita `continue-on-error` en `security-scan.yml`.

## Secrets

GHCR usa el `GITHUB_TOKEN` automático. Docker Hub es opcional; si falta `DOCKERHUB_USERNAME`, se omite:

- `DOCKERHUB_USERNAME`
- `DOCKERHUB_TOKEN`

## Etiquetas de la imagen

- SHA completo del commit: siempre
- `latest`: en `main`
- Nombre del tag: en tags
