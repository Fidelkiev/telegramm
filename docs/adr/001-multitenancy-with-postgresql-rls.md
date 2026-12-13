# ADR-001: Мультитенантность через PostgreSQL Row Level Security

## Status
Accepted

## Context
Необходимо обеспечить изоляцию данных клиентов (tenants) в SaaS-платформе TNC 2.0. Рассматривались варианты:

1. **Shared Database, Shared Schema + кодовая изоляция**
   - Просто, но риск утечки данных при багах
   
2. **Shared Database, Separate Schema**
   - Лучшая изоляция, но сложность управления схемами
   
3. **PostgreSQL RLS (Row Level Security)**
   - Изоляция на уровне БД, прозрачна для приложения
   - Встроенный механизм PostgreSQL

## Decision
Использовать PostgreSQL RLS с единой схемой:

- Каждая таблица содержит `tenant_id UUID NOT NULL`
- RLS-политики фильтруют строки по `current_setting('app.current_tenant')`
- Приложение устанавливает `tenant_id` через `SET LOCAL` на каждый запрос

## Consequences

### Positive
- Гарантированная изоляция данных на уровне СУБД
- Невозможно случайно получить данные другого tenant
- Простое масштабирование через Citus (партишонинг по tenant_id)

### Negative
- Необходимость передачи tenant_id в каждом запросе
- Небольшой оверхед на выполнение RLS-политик

## Implementation
```sql
-- Пример установки tenant_id
SET LOCAL app.current_tenant = 'uuid-tenant-id';

-- Все запросы автоматически фильтруются
SELECT * FROM messages;  -- только данные текущего tenant
```

## References
- PostgreSQL RLS Documentation: https://www.postgresql.org/docs/current/ddl-rowsecurity.html
- TNC Schema: `backend/app/db/migrations/001_initial_schema.sql`
