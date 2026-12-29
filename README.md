# Misskey Keycloak Gateway

Misskey Keycloak Gateway (MKG) 是一个用于将Misskey接入Keycloak SSO的中间件。该中间件以独立服务部署，无需修改Misskey代码即可运行。

## 系统架构

```mermaid
flowchart LR
    A[用户] --> K[Keycloak]
    A --> MKG --> M
    Q --> M
    Q[其他站点]
    subgraph 你的站点
        M[Misskey]
        MKG --> K --> MKG
    end
```