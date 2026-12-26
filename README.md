# 树洞 V2.0 · 班级匿名留言板（Flask 二次开发版）

在课程提供的树洞基础代码上完成大作业要求：
留言发布 / 删除、**点赞（AJAX 局部刷新）**、**昵称 + 内容双校验**、**界面重做**、
**全部路由挂在 `/学号` 下**、**记录留言者 IP 并展示所属省份**、**云平台部署（免 ngrok 公网访问）**。

---

## 一、项目结构

```
treehole-v2/
├── app.py              # Flask 后端：留言接口、点赞接口、IP 省份解析、学号路由
├── requirements.txt    # 依赖（只有 Flask）
├── treehole.db         # SQLite 数据库（含 likes / ip / province 字段）
├── public/
│   ├── index.html      # 页面结构
│   ├── style.css       # 界面样式（全部重写）
│   └── script.js       # 前端逻辑：渲染、点赞、校验、省份统计
└── README.md
```

## 二、跑起来（本地）

Windows（PowerShell / CMD）：

```bat
cd treehole-v2
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
python app.py
```

macOS / Linux：

```bash
cd treehole-v2
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

浏览器打开 <http://127.0.0.1:3000/249210102/>。
访问根路径 `/` 会自动跳转到学号首页。
服务读取环境变量 `PORT`，本机默认 3000，部署到云平台时由平台自动注入端口。

## 三、唯一要改的地方：学号

打开 `app.py` 最上面：

```python
STUDENT_ID = "249210102"   # ← 改成你自己的学号
```

改完保存、重启服务即可。所有页面、接口、CSS/JS 路径都会自动跟着变，
前端 `script.js` 是从浏览器地址栏读取前缀的，**不用再改第二处**。

## 四、数据库说明

`messages` 表结构：

| 字段 | 说明 |
| --- | --- |
| id | 自增主键 |
| author | 昵称 |
| content | 留言内容 |
| time | 发布时间 |
| **likes** | 点赞数，默认 0（大作业新增） |
| ip | 留言者真实 IP（后端记录，不直接给前端） |
| province | IP 解析出的省份 |

`app.py` 启动时会自动建表，并且会检查旧库缺不缺字段，缺了就 `ALTER TABLE` 补上。
想彻底重来：删掉 `treehole.db` 再启动，会自动生成空库。

## 五、IP 省份是怎么来的

1. 后端依次读取 `CF-Connecting-IP` / `X-Forwarded-For` / `X-Real-IP`
   （云平台反向代理和 ngrok 都会带真实 IP），没有就退回 `request.remote_addr`；
2. 用「太平洋电脑网 IP 库」查省份，失败再用 `ip-api.com` 兜底，都失败记「未知」；
3. 结果存进数据库 `province` 字段，前端在每条留言下显示「🌏 来自 浙江省」，
   鼠标悬停可以看到脱敏后的 IP（如 `183.129.*.*`）；
4. 本机 / 同宿舍局域网访问会显示「本机/局域网」，这是正常的 ——
   手机 4G/5G 流量、别处同学访问才会显示真实省份。

## 六、公网访问：Render 部署（选做要求，免 ngrok）

项目已配好 `render.yaml` / `Procfile`，`app.py` 会读取 Render 注入的 `PORT` 环境变量，
并监听 `0.0.0.0`；`treehole.db` 随源码一起上传。

在 VS Code 中操作：

1. 注册 <https://github.com> 和 <https://render.com>（Render 支持 GitHub 一键登录）；
2. VS Code 左侧「源代码管理」→「发布到 GitHub」，把 `treehole-v2` 整个文件夹推到新仓库
   （注意仓库根目录要能看到 `app.py`、`requirements.txt`、`render.yaml`、`treehole.db`）；
3. 登录 Render → **New + → Web Service** → 选择刚上传的 GitHub 仓库；
4. Render 会自动识别 `render.yaml`（或手动填写）：
   - **Build Command**：`pip install -r requirements.txt`
   - **Start Command**：`python app.py`
5. 点 **Deploy**，等 1~3 分钟，得到 `https://<服务名>.onrender.com`；
6. 提交给老师的最终地址是 `https://<服务名>.onrender.com/249210102/`
   （根路径 `/` 会自动 302 跳转到学号首页）。

> 免费版 Render 闲置约 15 分钟会休眠，首次访问需要等几十秒唤醒；
> 容器重启后运行时新增数据可能重置，提交包里的 `treehole.db` 保留了完整留言数据。
>
> 若改用「本机 + ngrok」（必做项）：运行 `python app.py` 后另开终端 `ngrok http 3000`，
> 提交 `https://xxxx.ngrok-free.app/249210102/`；免费版域名每次重启会变，且电脑不能休眠。

## 七、常见问题

**1. 页面没有样式（CSS 不见了）**
检查地址栏是否是 `/249210102/`（带学号）。`index.html` 里用的是相对路径
`style.css`、`script.js`，只要你从学号路径进入就没问题。

**2. 点赞后刷新，数字变回去了？**
说明点赞没写进数据库。本项目点赞接口是 `UPDATE ... likes = likes + 1` 后 `commit()`，
刷新后仍然保留。若数字不变，按 F12 看 Network 里 `/api/messages/<id>/like` 是否 404/500。

**3. 部署到云端后重启服务数据就没了？**
免费云平台的容器磁盘在重新部署/重启时可能重置，导致云端新留言丢失。
因此提交包里保留了完整的 `treehole.db`（含测试留言与省份数据），
恢复时把该数据库文件放回项目根目录重新部署即可。

**4. 省份显示「未知」**
外部 IP 库请求超时或被网络拦截。换手机流量访问试试，或者稍等重试。

**5. 端口被占用**
本机运行时设置环境变量 `PORT=3001`（或改 `app.py` 默认值），同时 ngrok 改成 `ngrok http 3001`。

## 八、提交清单

- [ ] 在线文档表格：学号 + 姓名 + 网站 URL（`https://<服务名>.onrender.com/249210102/`）
- [ ] 最后一列「项目备注或说明文档在线链接」：把《项目说明与AI使用说明.md》内容贴到腾讯文档/飞书文档，分享设为「获得链接的人可查看」
- [ ] 源码 + 资源包压缩上传：`treehole-v2` 整个文件夹打 zip，**务必包含 `treehole.db`**
      （`.venv` 文件夹不要打包，`__pycache__` 也删掉）
- [ ] 请至少 4 位同学用不同网络（手机流量最好）留言，页面上能显示他们来自哪个省
