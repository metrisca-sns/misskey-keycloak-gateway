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

## API 端点

### 反向代理端点

```
ANY /api/*
```

代理Misskey API请求，将MKG Token替换为真实Misskey Token。

### 登录发起端点

```
GET /_keycloak/login
```

始终返回`303 See Other`，将用户跳转至Keycloak进行登录。

### 登录回调端点

```
GET /_keycloak/callback
```

验证Keycloak返回的OAuth code，将用户登录到Misskey账户。

### 注销端点

```
POST /_keycloak/backchannel-logout
```

OpenID Connect 后端通道注销端点。