# 需求管理系统 — 项目架构与 API 设计说明书

> 版本：v1.0  
> 技术栈：Rust 1.80+ / Axum 0.8+ / SQLx 0.8+ / Tera 1.20+ / HTMX 2.0+ / Bootstrap 5.3

---

## 一、项目初始化

```bash
cargo init req_manager
```

### Cargo.toml

```toml
[package]
name = "req_manager"
version = "0.1.0"
edition = "2021"

[dependencies]
# Web 框架
axum = { version = "0.8", features = ["macros"] }
tokio = { version = "1", features = ["full"] }
tower = "0.5"
tower-http = { version = "0.6", features = ["cors", "trace", "fs"] }

# 模板引擎
tera = "1.20"

# 数据库
sqlx = { version = "0.8", features = [
    "runtime-tokio", "postgres", "uuid", "chrono",
    "migrate"
] }

# 序列化
serde = { version = "1", features = ["derive"] }
serde_json = "1"

# 认证与会话
tower-sessions = "0.13"
password-auth = "1.0.0"   # Argon2

# 工具
uuid = { version = "1", features = ["v4", "serde"] }
chrono = { version = "0.4", features = ["serde"] }
thiserror = "2"
tracing = "0.1"
tracing-subscriber = { version = "0.3", features = ["env-filter"] }
tracing-appender = "0.2"
dotenvy = "0.15"

# CSV/Excel 导入导出
csv = "1.3"
calamine = "0.26"       # 读 .xlsx
rust_xlsxwriter = "0.78" # 写 .xlsx

# Markdown 渲染
comrak = "0.30"

# 验证
validator = { version = "0.18", features = ["derive"] }

[dev-dependencies]
tower-http = { version = "0.6", features = ["validate-request"] }
```

---

## 二、目录结构

```
req_manager/
├── Cargo.toml
├── .env                        # DATABASE_URL, SECRET_KEY
├── migrations/                 # SQLx migrations
│   ├── 001_create_users.sql
│   ├── 002_create_products.sql
│   └── ...
├── src/
│   ├── main.rs                 # 入口：启动服务
│   ├── config.rs               # 配置读取（环境变量）
│   ├── db.rs                   # 数据库连接池初始化 + migrate
│   ├── error.rs                # 统一错误类型
│   │
│   ├── models/                 # 数据模型（对应表结构）
│   │   ├── mod.rs
│   │   ├── user.rs
│   │   ├── product.rs
│   │   ├── requirement.rs
│   │   ├── project.rs
│   │   ├── bug.rs
│   │   ├── test_case.rs
│   │   └── activity.rs
│   │
│   ├── handlers/               # HTTP 路由处理函数
│   │   ├── mod.rs
│   │   ├── auth.rs             # 注册/登录/退出
│   │   ├── home.rs             # 首页仪表盘
│   │   ├── product.rs          # 产品 CRUD
│   │   ├── requirement.rs      # 需求 CRUD
│   │   ├── project.rs          # 项目 CRUD
│   │   ├── iteration.rs        # 迭代管理
│   │   ├── bug.rs              # Bug 管理
│   │   └── test_case.rs        # 测试用例
│   │
│   ├── middleware/             # Axum middleware
│   │   ├── mod.rs
│   │   └── auth.rs            # 登录校验 + 权限检查
│   │
│   ├── services/               # 业务逻辑层（可选，将 handler 中的逻辑拆分）
│   │   ├── mod.rs
│   │   └── requirement.rs
│   │
│   ├── templates/              # Tera 模板文件
│   │   ├── base.html           # 基础布局
│   │   ├── partials/           # 可复用片段
│   │   │   ├── nav.html
│   │   │   ├── sidebar.html
│   │   │   ├── pagination.html
│   │   │   └── toast.html
│   │   ├── auth/
│   │   │   ├── login.html
│   │   │   └── register.html
│   │   ├── home/
│   │   │   └── dashboard.html
│   │   ├── products/
│   │   │   ├── list.html
│   │   │   ├── form.html
│   │   │   └── modules.html
│   │   ├── requirements/
│   │   │   ├── list.html
│   │   │   ├── form.html
│   │   │   ├── detail.html
│   │   │   └── import.html
│   │   ├── projects/
│   │   │   ├── list.html
│   │   │   ├── form.html
│   │   │   ├── kanban.html
│   │   │   └── members.html
│   │   ├── bugs/
│   │   │   ├── list.html
│   │   │   ├── form.html
│   │   │   └── detail.html
│   │   └── test_cases/
│   │       ├── list.html
│   │       ├── form.html
│   │       └── execute.html
│   │
│   ├── static/                 # 静态文件
│   │   ├── css/
│   │   │   └── app.css         # 自定义样式（Bootstrap 覆盖）
│   │   └── js/
│   │       └── app.js          # 少量自定义 JS
│   │
│   └── utils/
│       ├── mod.rs
│       ├── pagination.rs       # 分页工具
│       ├── serial_no.rs        # 编号生成
│       └── markdown.rs         # Markdown 转 HTML
```

---

## 三、Axum 路由设计

### 3.1 路由总表

```
// ──── 认证 ────
GET     /auth/login             → handlers::auth::login_page
POST    /auth/login             → handlers::auth::login
GET     /auth/register          → handlers::auth::register_page
POST    /auth/register          → handlers::auth::register
POST    /auth/logout            → handlers::auth::logout

// ──── 首页 ────
GET     /                       → handlers::home::dashboard
GET     /api/dashboard          → handlers::home::dashboard_data (HTMX)

// ──── 产品线 ────
GET     /product-lines          → handlers::product::product_line_page
POST    /product-lines          → handlers::product::create_product_line
PUT     /product-lines/{id}     → handlers::product::update_product_line
DELETE  /product-lines/{id}     → handlers::product::delete_product_line

// ──── 产品 ────
GET     /products                → handlers::product::list
POST    /products                → handlers::product::create
GET     /products/new            → handlers::product::create_page
GET     /products/{id}           → handlers::product::detail (redirect to req list)
GET     /products/{id}/edit      → handlers::product::edit_page
PUT     /products/{id}           → handlers::product::update
DELETE  /products/{id}           → handlers::product::delete
GET     /products/export         → handlers::product::export_csv

// ──── 模块 ────
GET     /products/{id}/modules               → handlers::product::module_page
POST    /products/{id}/modules               → handlers::product::create_module
PUT     /products/{id}/modules/{mid}         → handlers::product::update_module
DELETE  /products/{id}/modules/{mid}         → handlers::product::delete_module

// ──── 需求 ────
GET     /products/{pid}/requirements           → handlers::requirement::list
GET     /products/{pid}/requirements/new        → handlers::requirement::create_page
POST    /products/{pid}/requirements            → handlers::requirement::create
GET     /products/{pid}/requirements/{rid}      → handlers::requirement::detail
GET     /products/{pid}/requirements/{rid}/edit → handlers::requirement::edit_page
PUT     /products/{pid}/requirements/{rid}      → handlers::requirement::update
POST    /products/{pid}/requirements/{rid}/status → handlers::requirement::change_status
POST    /products/{pid}/requirements/{rid}/split  → handlers::requirement::split
POST    /products/{pid}/requirements/{rid}/close  → handlers::requirement::close
POST    /products/{pid}/requirements/{rid}/reopen → handlers::requirement::reopen
GET     /products/{pid}/requirements/import       → handlers::requirement::import_page
POST    /products/{pid}/requirements/import       → handlers::requirement::import_csv
GET     /products/{pid}/requirements/export       → handlers::requirement::export_csv
POST    /products/{pid}/requirements/batch        → handlers::requirement::batch_action

// ──── 项目 ────
GET     /projects                   → handlers::project::list
GET     /projects/new               → handlers::project::create_page
POST    /projects                   → handlers::project::create
GET     /projects/{id}              → handlers::project::detail
GET     /projects/{id}/edit         → handlers::project::edit_page
PUT     /projects/{id}              → handlers::project::update
DELETE  /projects/{id}              → handlers::project::delete
GET     /projects/export            → handlers::project::export_csv

// ──── 项目 -> 成员 ────
GET     /projects/{id}/members              → handlers::project::members_page
POST    /projects/{id}/members              → handlers::project::add_member
PUT     /projects/{id}/members/{mid}        → handlers::project::update_member_role
DELETE  /projects/{id}/members/{mid}        → handlers::project::remove_member

// ──── 迭代 ────
GET     /projects/{pid}/iterations               → handlers::iteration::list
POST    /projects/{pid}/iterations               → handlers::iteration::create
PUT     /projects/{pid}/iterations/{iid}/status  → handlers::iteration::change_status
GET     /projects/{pid}/iterations/{iid}/plan    → handlers::iteration::plan_page
POST    /projects/{pid}/iterations/{iid}/plan    → handlers::iteration::save_plan

// ──── 项目需求 ────
GET     /projects/{pid}/requirements    → handlers::project::requirement_list
GET     /projects/{pid}/kanban          → handlers::project::kanban

// ──── 版本 ────
GET     /products/{pid}/versions                → handlers::bug::version_list
POST    /products/{pid}/versions                → handlers::bug::create_version
PUT     /products/{pid}/versions/{vid}          → handlers::bug::update_version
POST    /products/{pid}/versions/{vid}/release  → handlers::bug::release_version
GET     /products/{pid}/versions/{vid}          → handlers::bug::version_detail

// ──── Bug ────
GET     /bugs                      → handlers::bug::list
GET     /bugs/new                  → handlers::bug::create_page
POST    /bugs                      → handlers::bug::create
GET     /bugs/{id}                 → handlers::bug::detail
GET     /bugs/{id}/edit            → handlers::bug::edit_page
PUT     /bugs/{id}                 → handlers::bug::update
POST    /bugs/{id}/assign          → handlers::bug::assign
POST    /bugs/{id}/fix             → handlers::bug::fix
POST    /bugs/{id}/verify          → handlers::bug::verify
POST    /bugs/{id}/close           → handlers::bug::close
POST    /bugs/{id}/reopen          → handlers::bug::reopen
GET     /bugs/import               → handlers::bug::import_page
POST    /bugs/import               → handlers::bug::import_csv
GET     /bugs/export               → handlers::bug::export_csv
POST    /bugs/batch                → handlers::bug::batch_action

// ──── 测试用例 ────
GET     /test-cases                    → handlers::test_case::list
GET     /test-cases/new                → handlers::test_case::create_page
POST    /test-cases                    → handlers::test_case::create
GET     /test-cases/{id}               → handlers::test_case::detail
GET     /test-cases/{id}/edit          → handlers::test_case::edit_page
PUT     /test-cases/{id}               → handlers::test_case::update
DELETE  /test-cases/{id}               → handlers::test_case::delete
POST    /test-cases/{id}/execute       → handlers::test_case::execute
GET     /test-cases/import             → handlers::test_case::import_page
POST    /test-cases/import             → handlers::test_case::import_csv
GET     /test-cases/export             → handlers::test_case::export_csv
POST    /test-cases/batch              → handlers::test_case::batch_action

// ──── 效能 ────
GET     /dashboard/efficiency   → handlers::home::efficiency
GET     /api/efficiency/summary → handlers::home::eff_summary (HTMX)
GET     /api/efficiency/trend   → handlers::home::eff_trend (HTMX JSON)
GET     /api/efficiency/burndown→ handlers::home::eff_burndown (HTMX JSON)
```

### 3.2 路由分组（Axum 组织）

```rust
// 在 main.rs 中
let app = Router::new()
    // 静态文件
    .nest_service("/static", ServeDir::new("src/static"))

    // 认证（公开）
    .route("/auth/login", get(handlers::auth::login_page).post(handlers::auth::login))
    .route("/auth/register", get(handlers::auth::register_page).post(handlers::auth::register))
    .route("/auth/logout", post(handlers::auth::logout))

    // 需要登录的路由组
    .route("/", get(handlers::home::dashboard))
    .route("/api/dashboard", get(handlers::home::dashboard_data))

    // 产品 + 产品线 + 模块
    .nest("/product-lines", product_line_routes())
    .nest("/products", product_routes())

    // 需求（嵌套在产品下）
    .nest("/products/{pid}/requirements", requirement_routes())
    .nest("/products/{pid}/modules", module_routes())
    .nest("/products/{pid}/versions", version_routes())

    // 项目
    .nest("/projects", project_routes())

    // Bug / 用例（顶层路由，通过筛选参数选产品）
    .nest("/bugs", bug_routes())
    .nest("/test-cases", test_case_routes())

    // 效能
    .route("/dashboard/efficiency", get(handlers::home::efficiency))
    .route("/api/efficiency/*", get(handlers::home::efficiency_api))

    // 中间件
    .layer(middleware::auth::require_auth())  // 全局登录检查
    .layer(TraceLayer::new_for_http())
    .layer(CorsLayer::permissive());
```

---

## 四、main.rs 骨架（Phase 1 起点）

```rust
#[tokio::main]
async fn main() {
    // 1. 加载环境变量
    dotenvy::dotenv().ok();

    // 2. 初始化日志
    tracing_subscriber::fmt()
        .with_env_filter(
            EnvFilter::try_from_default_env()
                .unwrap_or_else(|_| EnvFilter::new("info"))
        )
        .init();

    // 3. 建立数据库连接池
    let pool = db::init_pool().await;

    // 4. 执行 migration
    db::run_migrations(&pool).await;

    // 5. 构建路由
    let app = create_router(pool);

    // 6. 启动
    let listener = tokio::net::TcpListener::bind("0.0.0.0:3000").await.unwrap();
    tracing::info!("🚀 Server started on http://0.0.0.0:3000");
    axum::serve(listener, app).await.unwrap();
}
```

---

## 五、关键 crate 用途说明

| crate | 用途 | 为什么选 |
|-------|------|---------|
| **axum** | Web 框架 | tokio 官方，Rust 生态最主流，组合子风格 |
| **sqlx** | 数据库 | 编译期 SQL 检查，不学 ORM，手写 SQL |
| **tera** | 模板引擎 | 语法类似 Jinja2/Django，和 Python 用户最亲和 |
| **tower-sessions** | 会话管理 | 原生 Axum 集成，基于 Cookie |
| **password-auth** | 密码哈希 | 封装 Argon2，简单易用 |
| **calamine** | 读 Excel | 纯 Rust，无依赖，读取 .xlsx |
| **rust_xlsxwriter** | 写 Excel | 纯 Rust，写入 .xlsx |
| **comrak** | Markdown 渲染 | CommonMark 兼容，可配置 |
| **csv** | CSV 读写 | Rust 标准选择 |
| **validator** | 表单校验 | 派生宏，少写样板代码 |

---

## 六、统一错误处理

```rust
// src/error.rs
#[derive(Debug, thiserror::Error)]
pub enum AppError {
    #[error("未登录")]
    Unauthorized,

    #[error("无权限")]
    Forbidden,

    #[error("资源未找到: {0}")]
    NotFound(String),

    #[error("校验失败: {0}")]
    Validation(String),

    #[error("数据库错误: {0}")]
    Database(#[from] sqlx::Error),

    #[error("内部错误: {0}")]
    Internal(String),
}

// 实现 IntoResponse，让 Axum 自动处理错误 → HTML 页面
impl IntoResponse for AppError {
    fn into_response(self) -> Response {
        let (status, message) = match &self {
            AppError::Unauthorized => (StatusCode::UNAUTHORIZED, self.to_string()),
            AppError::Forbidden => (StatusCode::FORBIDDEN, self.to_string()),
            AppError::NotFound(_) => (StatusCode::NOT_FOUND, self.to_string()),
            AppError::Validation(_) => (StatusCode::UNPROCESSABLE_ENTITY, self.to_string()),
            _ => (StatusCode::INTERNAL_SERVER_ERROR, "服务器内部错误".into()),
        };
        // 返回 404.html / 500.html 等错误页面
        (status, render_error_page(status, message)).into_response()
    }
}
```

---

## 七、认证中间件设计

```rust
// src/middleware/auth.rs

// 从 session 中提取当前用户
pub async fn require_auth(
    session: Session,
    req: Request<Body>,
    next: Next,
) -> Result<Response, AppError> {
    let user_id: Option<Uuid> = session.get("user_id").await.unwrap_or(None);
    match user_id {
        Some(uid) => {
            // 将用户 ID 注入到 Request 扩展中
            req.extensions_mut().insert(uid);
            Ok(next.run(req).await)
        }
        None => {
            // 未登录 → 重定向到登录页（API 请求返回 401）
            if req.headers().get("HX-Request").is_some() {
                // HTMX 请求 → 返回 HX-Redirect 头
                let mut resp = Response::new(Body::empty());
                resp.headers_mut()
                    .insert("HX-Redirect", "/auth/login".parse().unwrap());
                Ok(resp)
            } else {
                Ok(Redirect::to("/auth/login").into_response())
            }
        }
    }
}

// 在产品内检查权限
pub async fn require_product_role(
    session: Session,
    Path(product_id): Path<Uuid>,
    req: Request<Body>,
    next: Next,
) -> Result<Response, AppError> {
    let user_id: Uuid = req.extensions().get().copied().unwrap();
    let role = get_product_role(user_id, product_id).await?;

    // 最低要求 participant，如果没有则 403
    if role.is_none() || role.unwrap() == "reader" {
        return Err(AppError::Forbidden);
    }
    req.extensions_mut().insert(role.unwrap());
    Ok(next.run(req).await)
}
```

---

## 八、开发流程说明

### Phase 1 第一步要做的事

1. `cargo init req_manager` — 创建项目
2. 编辑 `Cargo.toml` — 填入依赖
3. 创建 `.env` 文件：
   ```
   DATABASE_URL=postgres://postgres:password@localhost:5432/req_manager
   SECRET_KEY=your-64-char-random-secret
   RUST_LOG=info
   ```
4. 创建数据库：
   ```bash
   createdb req_manager
   ```
5. 创建 `src/main.rs`、`src/config.rs`、`src/db.rs` 骨架
6. 创建 migrations 目录并写 `001_create_users.sql`
7. 启动 server → `cargo run`
8. 访问 `http://localhost:3000/auth/register` 测试

### 重要约定

| 约定 | 说明 |
|------|------|
| Handler 返回 `impl IntoResponse` | 统一用 `(StatusCode, Html<String>)` 或模板渲染 |
| 所有页面用 Tera 渲染 | handler 中 `tera.render("path/to/template.html", &ctx)` |
| HTMX 交互 | 局部更新用 handler 返回 HTML 片段，不由前端渲染 |
| 分页 | 统一用 `src/utils/pagination.rs` 中的 `Paginator` |
| 错误 | 统一用 `src/error.rs` 中的 `AppError` |
| SQL 手写 | 不在代码中拼 SQL，全部写在 handler/model 中 |
