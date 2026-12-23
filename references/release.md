# H5 打包、提审与上线复核

## 打包与实玩

核对平台当次官方说明、CLI 版本和 materials +inspect 帮助。平台 ZIP 结构以目标项目当前预检为准。本技能的脚本适合相对路径、单入口的小型静态 H5 游戏。输入是人工核对过的纯运行目录，输出需是构建目录外的新路径。

~~~sh
python3 "$SKILL_DIR/scripts/pack_h5.py" "$BUILD_DIR" "$NEW_OUTPUT" --folder Game
~~~

把 SKILL_DIR 指向本技能目录。输出 Game.zip 的入口为 index.html，Game-TapTap.zip 的入口为 Game/index.html。manifest.json 记录各文件与 ZIP 的 SHA-256、字节数和解压服务目录。按实际包体结构只选匹配的那个上传。不要上传输出目录整体。以清单中对应的 serve_dir 作为静态服务根，本机 HTTP 实玩。若需额外的图集数据，核对内容后按相对路径传 --reviewed-file assets/atlas.json。

脚本仅检查入口中直接引用的资源、常见扩展名和解压完整性。不能发现所有脚本动态请求、CSS 引用或藏在允许格式中的业务数据。结合构建文件清单、浏览器网络记录及平台检查确认。脚本在内存中比较内容，不适用于大型分包项目。改动运行文件后生成新包和哈希。只改商店横图时保留原包及已验证的绑定。

## 复用官方 CLI

在项目内使用官方工具，先读 version、skills list 和相关命令 --help 或 schema。遇到项目镜像干扰时优先用已确认的官方版本和本机缓存，必要时只在当前命令指定 npm registry。不要覆写项目配置或重新发起已有的登录。对同一意图重试复用幂等键，新内容或目标换键。不要用旧项目编号、假定枚举或自动提交脚本。

| 阶段 | 复用的内置技能和操作 | 通过或停止的依据 |
|---|---|---|
| 确认身份 | taptap-identity、overview、app +list 全分页、list-versions | 核对开发者、同名草稿、游戏 ID、条目归属与目标站点。遇到多主体或冲突不能猜，等待明确选择 |
| 新建 | taptap-publish-game、game:create | 仅无匹配条目且已获授权时，确认角色、类别、H5、关卡属性和名称。预览后执行，保存返回 ID。再读 analyze-status、get-available-package-types 与 platform-status。已有正确游戏直接接续 |
| 核对资料 | taptap-app-edit、app get-module | 同一版本分别读取 basic-info、assets-upload、profile-promotion、developer-info、platform-status、release-settings、package。使用服务端当次返回的字段、原值、标签、尺寸、上限和必填条件 |
| 上传包体 | taptap-materials、taptap-package-management | 核实 ZIP 入口、方向、字节数、哈希。upload-h5-package 先预览再执行。记录包体 ID 与 H5 开发版本 ID，等待可绑定状态。不要暴露源码或本地证据 |
| 主包绑定 | app list-packages、select-package | 选 ready 的当前 H5 开发版本。main 槽位可用，且包位快照存在时原样回传 package_slots.main.expected。已有目标则直接复用。已有其他绑定时核对变更授权。绑定后再读主槽、类型、版本和修订 |
| 资质 | taptap-qualification、get-assessment、get-privacy-progress | 区分已保存、审核中、当前生效、未知与可选。按当前包体和发布意图核对角色、联网、内购、AI、IP、分级、隐私及平台要求的其他资料。扫描版本要匹配绑定版本，报告受限时附限制原因。只提交有证据且经本人确认的声明 |
| 正式资料和版本 | taptap-app-edit、save-changes、prepare-review-snapshot、precheck-review、submit-review | 读回字段和目标版本，明确风险、档期和各端入口。预检与提审使用同一档期。正式提交须在授权内，保留审核单并核对版本详情 |

### 物料和写入检查

- 图标来自原作，避免擅自切圆角。横图用游戏主体、场景和注册名称，保留可重绘源稿。按目标平台检查文字和构图。真实截图和实录反映核心玩法，不能拿合成图代替。推荐语按动态长度限制编写。缺资料时沿用已确认的本地创作授权。
- 图片引用使用上传回执的 url 和完整 info，截图按意图排序并选择数组操作。实机录屏回填正确场景返回的数字 videoId。已上传的物料还要写进对应字段。按当前值构造 expected，空值沿用服务端语义。写前预览，写后核对 updated_fields、stale 和各字段。冲突时重读，不强制覆盖。请求超时先查实际结果，再决定是否重试。
- 复核内容预审、业务阻断、资质警告及历史审核意见，各自注明来源。仅修改指出问题的素材或字段，重新回读并预审。未取得结论时如实说明。预审通过不能证明材料全部获批。遇到资质缺口说明影响，按用户对风险和继续提审的明确决定及服务端资格执行。对需本人操作、签约或付费的部分停止相应操作。
- 发布档期和各端分发分别核对。只用当前返回的可选状态。审核中先查看进度，避免重复提交。仅目标版本已具备待发布资格且用户要求时才执行相应发布操作。

## 版本核对

以下示例假设当前可执行程序为 taptap-cli，实际按环境替换。将提交时留存的审核单、版本稳定 ID、版本名和目标作用域分别记录。先核对主体与游戏，再按版本名查询，列表可能同时含新草稿和已发布版本。

~~~sh
taptap-cli app list-versions --dev-id "$DEV_ID" --app-id "$APP_ID"
taptap-cli app get-version --dev-id "$DEV_ID" --app-id "$APP_ID" --data "$VERSION_JSON"
python3 "$SKILL_DIR/scripts/review_evidence.py" "$SUBMIT_RECEIPT" "$DETAIL_RECEIPT" --version "$VERSION_NAME"
~~~

VERSION_JSON 按官方输入结构传版本名，如 {"version":"V-YYYYMMDD"}。DETAIL_RECEIPT 来自对应 get-version 的实际响应。脚本离线校对已受理回执与详情的版本名、稳定 ID、修订和状态。部分回执没有开发者与游戏 ID，调用前必须从命令作用域或记录核实。表结构变化时先检查官方 schema。不要把列表项的兼容编号当成稳定 ID，也不要假设审核单号恒等于版本 ID。

| 已取得的证据 | 可以报告的结论 |
|---|---|
| 上传成功，未读回主包 | 已上传，绑定待核对 |
| 正式提交返回 reviewing 和审核单 | 已受理，等待审核 |
| 同版本详情为 online，发布事件可复核 | 后台该版本已上线，记录时间及平台范围 |
| 公开页有对应游戏名、厂商、玩法和标签 | 按原文报告页面可见状态和入口，单独核实手机能否启动 |

使用独立浏览器读取公开页实际渲染结果。页面标题可能拼入“测试”等标签，区分注册名、标签和分发范围。状态不一致时同时列出，按时间、版本与来源解释，未确认原因单列。对外只附已核验的公开链接，内部回执和个人信息留在本地。

## 宣传图与美术提审门槛（驳回规避）

提审前按 SKILL.md「TapTap 宣传图与美术驳回规避」逐项自检并留证据：16:9/1:1 专门设计主视觉（非截图）、艺术字标题融入画面（无默认粗体、无半透明底框、无副标题）、主体玩法元素清晰、游戏内美术非几何色块且风格统一、UI 成套游戏化、无大面积留空、文字对比度足够。任一不过或预检有标题/素材 advisory，先整改再提审；美术驳回整改必须同时改宣传图与包体美术。
