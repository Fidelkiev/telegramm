# Фаза 4: Infrastructure & Deployment Guide

## Дата: 15.04.2026

## Содержание
1. [Архитектура инфраструктуры](#архитектура)
2. [Требования](#требования)
3. [Настройка Kubernetes](#kubernetes)
4. [Деплой приложения](#деплой)
5. [Мониторинг](#мониторинг)
6. [Бэкапы](#бэкапы)
7. [Масштабирование](#масштабирование)
8. [Откат изменений](#откат)

---

## Архитектура

```
┌─────────────────────────────────────────────────────────────────┐
│                           Ingress                                 │
│              (nginx-ingress-controller + cert-manager)            │
│                     SSL/TLS termination                           │
└───────────────────────────────┬───────────────────────────────────┘
                                │
        ┌───────────────────────┼───────────────────────┐
        │                       │                       │
        ▼                       ▼                       ▼
┌──────────────┐     ┌──────────────┐     ┌──────────────┐
│   tnc-api    │     │  tnc-admin   │     │  tnc-widget  │
│  (backend)   │     │   (React)    │     │   (static)   │
│              │     │              │     │              │
│  /api/v1/*   │     │  /admin/*    │     │  /widget/*   │
└──────┬───────┘     └──────────────┘     └──────────────┘
       │
       │ Internal Services
       ▼
┌─────────────────────────────────────────────────────────────────┐
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐         │
│  │  tnc-worker  │  │   postgres   │  │    redis     │         │
│  │   (3 pods)   │  │   (HA)       │  │   (cluster)  │         │
│  │              │  │              │  │              │         │
│  │  Consumers   │  │  Primary     │  │  Streams     │         │
│  │  from Redis  │  │  + Replica   │  │  DLQ         │         │
│  └──────────────┘  └──────────────┘  └──────────────┘         │
│                                                                 │
│  ┌──────────────┐  ┌──────────────┐                             │
│  │   temporal   │  │  prometheus  │                             │
│  │  (workflow)  │  │  + grafana   │                             │
│  └──────────────┘  └──────────────┘                             │
└─────────────────────────────────────────────────────────────────┘
```

---

## Требования

### Kubernetes Cluster
- **Версия:** 1.28+
- **Nodes:** 3+ (m5.large или аналог)
- **Storage:** StorageClass для PVC (gp2, standard, etc.)
- **Ingress:** nginx-ingress-controller
- **SSL:** cert-manager

### Инструменты CLI
```bash
# Установка инструментов
kubectl version --client  # v1.28.0+
helm version              # v3.12.0+
```

### Облачные провайдеры (опционально)
- AWS EKS + RDS + ElastiCache
- GCP GKE + Cloud SQL + Memorystore
- Azure AKS + PostgreSQL + Redis

---

## Kubernetes

### 1. Установка зависимостей

```bash
# Добавление Helm репозиториев
helm repo add ingress-nginx https://kubernetes.github.io/ingress-nginx
helm repo add jetstack https://charts.jetstack.io
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update

# Установка nginx-ingress
helm upgrade --install ingress-nginx ingress-nginx/ingress-nginx \
  --namespace ingress-nginx \
  --create-namespace \
  --set controller.publishService.enabled=true

# Установка cert-manager
helm upgrade --install cert-manager jetstack/cert-manager \
  --namespace cert-manager \
  --create-namespace \
  --set installCRDs=true

# Установка kube-prometheus-stack
helm upgrade --install prometheus prometheus-community/kube-prometheus-stack \
  --namespace monitoring \
  --create-namespace \
  --set grafana.enabled=true \
  --set prometheus.prometheusSpec.serviceMonitorSelectorNilUsesHelmValues=false
```

### 2. Настройка SSL (Let's Encrypt)

```bash
# Создание ClusterIssuer
cat <<EOF | kubectl apply -f -
apiVersion: cert-manager.io/v1
kind: ClusterIssuer
metadata:
  name: letsencrypt-prod
spec:
  acme:
    server: https://acme-v02.api.letsencrypt.org/directory
    email: admin@tnc.app
    privateKeySecretRef:
      name: letsencrypt-prod
    solvers:
    - http01:
        ingress:
          class: nginx
EOF
```

---

## Деплой

### 1. Подготовка секретов

```bash
# Создание namespace
kubectl apply -f infra/k8s/namespace.yaml

# Кодирование секретов в base64
export DB_PASSWORD=$(openssl rand -base64 32)
export SECRET_KEY=$(openssl rand -base64 32)
export OPENAI_API_KEY="your-openai-key"
export TELEGRAM_WEBHOOK_SECRET=$(openssl rand -base64 32)

# Применение секретов
kubectl create secret generic tnc-secrets \
  --namespace=tnc \
  --from-literal=DATABASE_URL="postgresql+asyncpg://tnc:${DB_PASSWORD}@postgres:5432/tnc" \
  --from-literal=REDIS_URL="redis://redis:6379/0" \
  --from-literal=OPENAI_API_KEY="${OPENAI_API_KEY}" \
  --from-literal=SECRET_KEY="${SECRET_KEY}" \
  --from-literal=TELEGRAM_WEBHOOK_SECRET="${TELEGRAM_WEBHOOK_SECRET}" \
  --dry-run=client -o yaml | kubectl apply -f -
```

### 2. Применение манифестов

```bash
# ConfigMap
kubectl apply -f infra/k8s/configmap.yaml

# PostgreSQL (или используйте managed service)
kubectl apply -f infra/k8s/postgres.yaml  # если есть

# Redis (или используйте managed service)
kubectl apply -f infra/k8s/redis.yaml  # если есть

# Приложение
kubectl apply -f infra/k8s/deployment-backend.yaml
kubectl apply -f infra/k8s/deployment-worker.yaml
kubectl apply -f infra/k8s/deployment-admin.yaml

# Services
kubectl apply -f infra/k8s/service-backend.yaml
kubectl apply -f infra/k8s/service-admin.yaml

# Ingress с SSL
kubectl apply -f infra/k8s/ingress.yaml

# HPA
kubectl apply -f infra/k8s/hpa.yaml

# CronJobs (бэкапы)
kubectl apply -f infra/k8s/backup-cronjob.yaml
```

### 3. Проверка статуса

```bash
# Проверка pods
kubectl get pods -n tnc -w

# Проверка services
kubectl get svc -n tnc

# Проверка ingress
kubectl get ingress -n tnc

# Проверка HPA
kubectl get hpa -n tnc

# Логи
kubectl logs -f deployment/tnc-backend -n tnc
kubectl logs -f deployment/tnc-worker -n tnc
```

---

## Мониторинг

### Prometheus Metrics

```bash
# Порт-форвардинг для доступа
kubectl port-forward svc/prometheus-kube-prometheus-prometheus 9090:9090 -n monitoring

# Открыть http://localhost:9090
```

### Grafana Dashboards

```bash
# Порт-форвардинг
kubectl port-forward svc/prometheus-grafana 3000:80 -n monitoring

# Открыть http://localhost:3000
# Default credentials: admin/prom-operator
```

**Импорт дашбордов:**
1. Создать dashboard из `infra/monitoring/grafana-dashboard.json`
2. Настроить datasource Prometheus

### Алертинг

**Настроенные алерты:**
- `TNCBackendDown` — критический, backend недоступен
- `TNCBackendHighErrorRate` — предупреждение, >10% ошибок
- `TNCBackendHighLatency` — предупреждение, p95 >2s
- `TNCRedisDisconnected` — предупреждение, потеря соединения
- `TNCLLMHighCost` — предупреждение, >$10/час

**Интеграция с мессенджерами:**
```yaml
# Добавить в alertmanager-config
receivers:
- name: telegram-alerts
  telegram_configs:
  - bot_token: "your-bot-token"
    chat_id: "your-chat-id"
    message: '{{ template "tnc.alert" . }}'
```

---

## Бэкапы

### Автоматические бэкапы

**PostgreSQL:**
- Ежедневно в 2:00 AM
- Хранение: 7 дней локально + S3 Glacier
- Формат: `tnc_YYYYMMDD_HHMMSS.sql.gz`

**Redis:**
- Ежедневно в 3:00 AM
- Хранение: 3 дня
- Формат: `redis_YYYYMMDD_HHMMSS.rdb`

### Ручной бэкап

```bash
# PostgreSQL
kubectl exec -it deployment/postgres -n tnc -- \
  pg_dump -U tnc tnc | gzip > backup_$(date +%Y%m%d).sql.gz

# Redis
kubectl exec -it deployment/redis -n tnc -- \
  redis-cli BGSAVE
kubectl cp redis:/data/dump.rdb ./redis_backup.rdb
```

### Восстановление

```bash
# PostgreSQL
zcat backup_20240115.sql.gz | kubectl exec -i deployment/postgres -n tnc -- \
  psql -U tnc tnc

# Redis
kubectl cp redis_backup.rdb redis:/data/dump.rdb
kubectl exec deployment/redis -n tnc -- redis-cli CONFIG SET appendonly no
kubectl exec deployment/redis -n tnc -- redis-cli DEBUG RELOAD
```

---

## Масштабирование

### Ручное масштабирование

```bash
# Backend
kubectl scale deployment tnc-backend --replicas=5 -n tnc

# Worker (зависит от нагрузки на очередь)
kubectl scale deployment tnc-worker --replicas=10 -n tnc

# Admin (обычно не требует масштабирования)
kubectl scale deployment tnc-admin --replicas=3 -n tnc
```

### Автоматическое масштабирование (HPA)

**Backend:**
- Min: 2 pods
- Max: 10 pods
- Триггер: CPU > 70%

**Worker:**
- Min: 3 pods
- Max: 20 pods
- Триггеры:
  - CPU > 70%
  - Redis stream messages > 100 (кастомная метрика)

**Admin:**
- Min: 2 pods
- Max: 5 pods
- Триггер: CPU > 70%

### Масштабирование БД

**PostgreSQL (managed):**
- AWS RDS: изменить instance type
- GCP Cloud SQL: vertical scaling
- Self-hosted: patroni + replicas

**Redis:**
- Redis Cluster для шардирования
- Sentinel для HA

---

## Откат

### Откат deployment

```bash
# История ревизий
kubectl rollout history deployment/tnc-backend -n tnc

# Откат к предыдущей версии
kubectl rollout undo deployment/tnc-backend -n tnc

# Откат к конкретной ревизии
kubectl rollout undo deployment/tnc-backend --to-revision=2 -n tnc

# Проверка статуса
kubectl rollout status deployment/tnc-backend -n tnc
```

### Откат в CI/CD

```bash
# В GitHub Actions: workflow_dispatch с параметром revision
git log --oneline  # найти коммит
git revert <commit-hash>
git push origin main  # запустит новый деплой
```

---

## Troubleshooting

### Проблемы с pods

```bash
# Описание pod
kubectl describe pod <pod-name> -n tnc

# Логи
kubectl logs <pod-name> -n tnc --tail=100

# Предыдущие логи (если pod рестартовал)
kubectl logs <pod-name> -n tnc --previous

# Exec в pod для отладки
kubectl exec -it <pod-name> -n tnc -- /bin/sh
```

### Проблемы с ingress

```bash
# Проверка ingress
kubectl describe ingress tnc-ingress -n tnc

# Проверка cert-manager
kubectl describe certificate tnc-tls -n tnc

# Логи ingress-controller
kubectl logs -l app.kubernetes.io/name=ingress-nginx -n ingress-nginx
```

### Проблемы с БД

```bash
# Проверка соединения
kubectl exec -it deployment/tnc-backend -n tnc -- \
  python -c "import asyncio; from app.db.session import get_db; print('OK')"

# Миграции
kubectl exec -it deployment/tnc-backend -n tnc -- \
  alembic upgrade head
```

---

## Производительность

### Бенчмарки

```bash
# Load testing с locust
pip install locust
locust -f tests/load/locustfile.py --host=https://api.tnc.app

# Тестирование endpoint
wrk -t12 -c400 -d30s https://api.tnc.app/api/v1/health
```

### Целевые метрики

| Метрика | Target | Limit |
|---------|--------|-------|
| API Latency p95 | < 200ms | 500ms |
| API Latency p99 | < 500ms | 1000ms |
| Error Rate | < 0.1% | 1% |
| Availability | 99.9% | 99.5% |
| DB CPU | < 70% | 90% |
| Redis Memory | < 80% | 95% |

---

## Чек-лист Production

- [ ] SSL сертификаты настроены
- [ ] Secrets вне Git (Kubernetes Secrets / Vault)
- [ ] Бэкапы настроены и протестированы
- [ ] Мониторинг и алертинг работают
- [ ] HPA включен и протестирован
- [ ] Rate limiting настроен
- [ ] WAF/Cloudflare (опционально)
- [ ] DDoS protection (опционально)
- [ ] CDN для статики (опционально)
- [ ] Runbook для on-call

---

## Полезные команды

```bash
# Полный редеплой
kubectl rollout restart deployment/tnc-backend -n tnc
kubectl rollout restart deployment/tnc-worker -n tnc
kubectl rollout restart deployment/tnc-admin -n tnc

# Обновление образа
kubectl set image deployment/tnc-backend backend=tnc/backend:v2.0.1 -n tnc

# Просмотр событий
kubectl get events -n tnc --sort-by=.metadata.creationTimestamp

# Топ ресурсов
kubectl top pods -n tnc
kubectl top nodes

# Логи всех pods сервиса
kubectl logs -f -l app=tnc-backend -n tnc --tail=100
```

---

**Статус:** ✅ Production Ready

**Контакты:**
- On-call: devops@tnc.app
- Emergency: +7-XXX-XXX-XXXX
