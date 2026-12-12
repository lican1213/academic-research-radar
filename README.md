# Academic Research Radar

给经济学论文使用的**文献候选发现器**。GitHub Actions 定时拉取公开元数据，保留跨次去重状态；ChatGPT 每日任务再核验官方页面、读摘要或正文，并判断是否值得进入现有论文。

> **供同学 Fork 独立使用：** [同学 Fork / 激活扫描 / 配置自己研究方向的上手指南](docs/FORK_START_HERE.md) · [ChatGPT 每日研究雷达定时提示词（复制到同学自己的账号）](docs/CHATGPT_DAILY_TASK_TEMPLATE.md)。Fork 默认会复制上游的历史 data，第一次独立扫描会自动初始化自己的 `seen` 去重状态；`radar_profile.json` 是可选但建议设置的个人选题配置，不设置则仍按照本仓库作者原 P0—P4 方向工作。**GitHub Fork 本身不会创建同学的 ChatGPT 定时任务，也不会复制 Apps 授权。**

这不是自动写文献综述的工具，也不替代中文期刊人工检索。它只输出**可核验的候选与来源健康状态**。

## 工作流程

```
Crossref + arXiv (英文/开放元数据) + 中文九刊 (出版方目录/权威目录索引)
    -> 时间窗筛选 -> 主题打分 -> DOI/arXiv/标题去重
    -> data/latest.json / data/latest.md + data/seen.json + data/chinese_seen.json
    -> data/daily_handoff.json (当次证据 + 48小时可见提交历史)
    -> ChatGPT 每日核对原文并筛出高价值增量
```

### 日报冷启动

1. 从目标仓库（上游或自己的 Fork）的 main 固定当前提交 SHA，先读 `data/daily_handoff.json`；核对 `repository`、`run_id`、`head_sha`、`scan_outcome`、`current_is_new_output`、`current_usable`、`current.generated_at`，独立读取对应 Actions run 及固定提交的 `data/latest.json`，确认原文件 Git blob SHA 与 `latest_blob_sha` 一致。Fork 还要核对 `data/fork_initialized.json` 和适用的 `radar_profile.json`；不得拿上游数据替代。
2. 当次扫描只看 `current`；日报还要读取 `history`、`window_start`、`history_status`、`history_gaps`，检查报告实际时间与证据窗的差距及当前数据是否仍在36小时可用窗内，按身份及事件区分新候选、历史补录和已经交付的重复项。历史覆盖仅指可见提交，不等于所有应有的调度都已执行。handoff 缺失、过时、不匹配或不可用时，回读原始快照和可见 Git 历史，并公开缺口；不能把旧产物充作新扫描。
3. 逐刊读取 `journals`，针对缺口回查原始 `chinese_journals` 的 `article_snapshot`、`source_attempts`、`rss` 与公开来源。分别报告工作流结论、当期期次绑定的目录链接、逐篇核验状态、RSS 时效及新增候选；RSS 线索和索引宣称篇数不算完整目录，零新增不等于没有新文章。标题/日期/全文的核验须另有真实来源证据。

如果 GitHub 连接不可用，尝试目标公开仓库的 raw JSON；仍读不到则明确说明仓库证据缺失，继续独立公开检索。

### 调度与时区

- Actions：每日 `22:17 UTC`、`10:17 UTC`，即北京时间次日 06:17、当日 18:17；另可手动运行。
- ChatGPT：每日北京时间 09:30 发送研究雷达，晨间日报按上述冷启动入口核对当次及历史增量，再实时补检。
- GitHub Actions 的 `schedule` 可能延迟甚至遗漏；以记录里的实际 `generated_at` 和 `source_status` 判断新鲜度，不能把预定时间说成完成时间。

## 源和边界

| 来源 | 自动化范围 | 边界 |
|---|---|---|
| Crossref REST | 带关键词的论文与工作论文元数据，包含中文词检索 | 入库/更新时间不等于发表日；摘要不一定存在 |
| arXiv API | 创新、专利文本、AI/供应链相关新稿、版本更新 | 预印本；需要区别 v1 与 v2，不等于正式发表 |
| 中文经济学七刊（逐刊目录状态监控） | `chinese_journals.py` 从《经济研究》《中国工业经济》《管理世界》《世界经济》《数量经济技术经济研究》《财经研究》《金融研究》《国际贸易问题》《世界经济研究》的公开目录/国家哲社文献中心目录提取期次、可验证文章链接、逐刊状态 | 对无法取得可验证文章链接的目录标为 `catalog_only`，不会伪称全文覆盖。期次不是发表日期 |
| 中文九刊深度核验、NBER、CEPR、RePEc、WIPO、USPTO、EPO | 每日 ChatGPT 对新候选和 `catalog_only/unverified/failed` 逐刊补查 | 官网更新滞后或抓取失败需要单独报告；搜索结果/元数据仅作候选 |

### 中文九刊逐刊状态

2026-12-07：财经研究优先官方RSS、六刊万方实测地址作为独立通道、旧CNKI兜底；每刊 `rss.attempts` 记录来源，`stale` 表示事件/期次滞后，不算增量覆盖。45天门仅用于RSS时效，不是论文发表日期。详见MOC。

2026-11-15：新增知网官方公开RSS（普通匿名会话，不登录或绕过访问控制），以及《国际贸易问题》《世界经济研究》。`status=rss_only` 表示RSS返回可核验文章线索但目录仍不完整；`rss.status`、`rss.article_count`、`rss.latest_event` 独立报告。RSS事件日期不是首发日期，`published_at` 仍为 null。参考 [Chinese-Literature-Skill](https://github.com/MartyYao/Chinese-Literature-Skill) 的订阅方式；若新通道访问失败，日报须逐刊独立检索官网、网络首发及权威索引。


每日 `data/latest.json` 新增 `chinese_journals`（九个刊名各一项）和 `chinese_new_candidates`，同时在 `source_status.chinese_journals` 报告整体健康。关键状态：

- `ok`：公开目录期次及文章详情链接均已解析。**不是全文阅读或发表日期验证**。
- `catalog_only`：只确认期次，未取得可靠文章链接，ChatGPT 必须独立补查该刊。
- `unverified`：页面返回但刊名/期次无法可靠识别；`stale_index`：当前页面期次落后于此前成功观察记录；`failed`：网络/内容类型失败。
- 目录新文章的 `first_observed_at` 是雷达**首次发现日期**；`toc_online_at` 是目录页面上的“在线出版日期”标记，它可能与单篇论文出版日不同；`published_at` 保持 null，直到核验单篇官方页面，禁止混用。
- `data/chinese_seen.json` 保存已见文章与最后成功期次。首次部署先建立已见基线，不将整期旧文章伪报为当日新文。
- 国家哲社文献中心为权威目录聚合源，并**非期刊出版社官网**；`source_kind=catalog` 明确标注。部分目录只有期次没有可解析的文章链接，属于待补查状态，不是“无新论文”。
- 2026-11-09实网验收：七刊均有逐刊健康状态；《世界经济》《财经研究》解析出文章（6/11条）；《数量经济技术经济研究》优先尝试编辑部官网，但GitHub runner目前遇HTTP 502，回退期次目录；《金融研究》官网证书hostname不匹配，不禁用TLS校验，回退目录且期次滞后。其余目录仍需ChatGPT逐刊核验。项目整体输出`degraded`为预期的诚实状态。
- 检索程序不认定扫描首次发现的旧刊文章为当日发表，也不将期次首页的链接当作文章链接。

默认关键词与打分只做**候选预筛**，不是论文质量评分。实际推荐需经 ChatGPT 核验：期刊官网或作者原文、作者、DOI、日期、文章内容、与当前研究设计的可迁移性。

研究主题优先级：耐心资本与国际专利布局（P0）、AI 与 OFDI/跨境供应链韧性（P1）、产业链协同出海与跨境供需关系稳定（P1A，与P1同级）、专利文本与突破式创新（P2）、机构投资者与创新（P3）、AI 与收入分配/生产率（P4）。该配置可在 `radar.py` 的 `QUERIES` 和 `PROJECT_TERMS` 中维护。

## 本地运行

要求 Python 3.11+，无第三方运行依赖。

```bash
python3 -m compileall -q radar.py chinese_journals.py tests
python3 -m unittest discover -s tests -v
python3 radar.py --out data --lookback-days 7
```

首次运行默认回溯 7 天，已有扫描状态时默认回溯 3 天，避免因为 GitHub 定时延迟漏掉跨日更新。参数 `--lookback-days` 可用于补扫，最长 30 天。每次运行最多保留 30 个候选，额外要求研究主题有至少两个相关维度（例如地缘政治冲击与 OFDI，而非泛泛外国直接投资）；各项目有独立上限，优先 P0；P1A 上限6，总上限仍为30。P1A 关注伙伴跟随投资、海外经营节点、关系存续/中断及邻近布局；普通本地仓储邻近不自动入选。相同 DOI、arXiv ID 或标准化标题合并，并对 arXiv 版本、标题与首次 DOI 出现进行变更识别。Crossref 摘要元数据小修不会触发“新论文”。`data/seen.json` 保存最近 180 天的索引以避免跨次重复推送，输出不转载论文摘要。

失败语义：单一来源不可用标记 `degraded`，全部失败标记 `failed` 并使 Action 失败；失败仍写 `latest.json` 供次日诊断。**没有新增不等于抓取失败；抓取失败也不等于没有新论文。**

## 与 ChatGPT 定时任务配合

每天先读 `data/latest.json` 的 `generated_at`、`status`、`source_status`、`new_candidates`、`chinese_journals`、`chinese_new_candidates`；只把其中有 DOI/arXiv/稳定链接的元数据当作候选。随后通过期刊官网、工作论文官网、中文期刊官方页面和其他一手来源补齐覆盖。

推荐决策的门槛由 ChatGPT 日报执行：项目匹配度和可执行性优先，0—3 篇重点，0—2 篇观察，不凑数。不要把本工具的 `prefilter_score` 当成论文质量分。

## 安装到新 GitHub 仓库

建立一个空的、默认分支为 `main` 的 GitHub 仓库（私有仓库也可）。把本项目**根目录里的内容**提交到新仓库根目录，包括隐藏的 `.github` 文件夹。随后打开 Actions → Academic Research Radar Scan → Run workflow，核验它是否真正拉到了 Crossref/arXiv 的公开元数据；日志中的 `ok/degraded`、`data/latest.json` 的实际时间戳才算运行证据。

工作流使用仓库自带的 `GITHUB_TOKEN` 提交去重状态，不需要自行创建密钥。如果组织策略禁止工作流写内容，需调整仓库的 Actions 写入权限；不能把“运行成功但没有保存状态”当作通过。

## 项目维护

- 变更与问题记录：[`MOC.md`](MOC.md)
- 工作流：`.github/workflows/scan.yml`；测试：`.github/workflows/ci.yml`
- 核心逻辑：`radar.py`、`chinese_journals.py`；对抗式测试：`tests/test_radar.py`
- 不存储受版权保护的论文全文、个人研究原始数据或私有稿件。

### 2026-11-16 三阶段数据契约
- `mixed_links` 表示存在不能绑定到所报期次的链接，必须独立补查。逐刊 `article_snapshot` 保存本轮解析题录、期次证据和链接，`link_verified=false` 不表示已访问详情页。历史或无期次记录只供审计，不进入正常增量队列；专用当期页近期在线标记仍可作待核线索。
- `last_issue_observed_at` 与文章级 `last_success_at` 分开。标题/DOI/规范化详情链接为身份别名，目录共用 URL 不作文章键。保留旧账本避免重发。
- 每日任务须核对具体文章标题、作者、出版日期和 DOI，并对缺口独立补检。预筛通过数不是新增交付数；索引补漏不是今日发表。

### 2026-11-19 中文目录请求预算

DNS解析失败的CNKI RSS在**本次扫描内**停止同域名重复请求；国哲社等源连续两次超时后本次跳过同域名余下请求，并把跳过标成失败，下一轮重新探测。经济研究、中国工业经济、管理世界优先国哲社公开桌面目录，失效时尝试移动目录。历史最新期仅作为诊断，不当本次文章级覆盖成功。此改动不绕过TLS、登录或付费权限，也不改变每日09:30日报与原扫描cron。

### 2026-11-19 逐刊独立公开目录回退（Stage 2）

《金融研究》和《管理世界》新增固定且经过期刊名/ISSN校验的维普公开期次索引兜底（非正式出版者）；《金融研究》先尝试原官方链接和规范无 www 站点。维普只有`目录/期次/声称篇数`，所以`index_claimed_paper_count`不等于抓到文章链接或已验证论文；扫描标记`catalog_only`，不生产新论文日期。诊断见各刊`source_attempts`，记录来源失败与采用来源。即使CI绿色，仍需通过生产run+最新JSON同SHA回读验收，并由ChatGPT独立查该刊的实际当期文章。

**Stage-3兼容：** 若某刊首次只有期次、没有文章，后续同一期首次取得可验证文章链接，写入独立的 `chinese_historical_backfill_leads`（`event_type=issue_backfill`），发表日期保持 `null`；不把旧刊文章称为当天新论文。全部备用来源失败时，`source_attempts` 逐条记录真实错误供日报人工补检。

### 2026-11-19 PDF 真实下载验收（可选、与定时扫描隔离）

Ponytail 最小验证：`.github/workflows/pdf-probe.yml` 只在 PDF 验收代码变动或手工触发时执行，**不修改现有每日两次元数据扫描**。通过已有金融研究正式详情页发现正文 PDF 的真实 `href`，然后 HTTPS 读取（保持证书和域名校验），核验 PDF 头/EOF、字节数、SHA256；如 Runner 配有 `pdftotext`，只记录文本可提取性和表格标识数，不保存版权全文。结果作为仅元数据的 Action artifact，可用真实 run SHA 回读。若官网 DNS/TLS 失败，则该 PDF 验收门 **FAIL**，不得凭官方页面上存在“正文”图标放行。另有华东师范大学公开的跨境电商供应链韧性论文 PDF 作工具链对照；对照 PDF 下载成功不能替代目标刊验收。首次全文实证分析仍由 ChatGPT 基于可获得的原文逐页核验，不自动生成论文事实。


### 2026-11-19 《金融研究》2026年第10期：官方 HTTP PDF 获取修正

真实 Runner [诊断 44469550771](https://github.com/lican1213/academic-research-radar/actions/runs/44469550771) 证明该期刊公开使用的 `http://www.jryj.org.cn/CN/abstract/abstract1663.shtml` 返回200、含正确论文题名和出版方给出的 PDF href；同域 `/CN/article/downloadArticleFile.do?attachType=PDF&id=1663` 亦返回200及真实 `%PDF-` 头。**不是验证码或浏览器自动化问题，原下载器把所有 HTTP 排除导致假阴性。** 官方 HTTPS 证书仍错配，不能禁用证书校验；仅为官方公开的6篇文章 `1662..1667` 开放严格同域、同协议和固定路径的 HTTP 访问。HTTP 不具备传输完整性/服务端身份加密认证，后续证书修复时应优先恢复 HTTPS；当前必须另外核对 PDF 正文题名、期次页数、字节大小、SHA256和可提取文本。PDF 和版权正文仍只在内存中处理，不提交到仓库/Artifact。独立 `PDF Acceptance` 实际验收6篇均需下载和正文对应核验通过；主研究雷达及调度不变。


### 2026-11-19 PDF 验收已通过（不是摘要链接）

实网 [Actions #44470870725](https://github.com/lican1213/academic-research-radar/actions/runs/44470870725) 已完整下载并在 Runner 内存中解析《金融研究》2026年第10期前6篇，全部 `pdf_download_verified=true`、`text_extraction=ok`、`title_match=true`、`page_count_matches=true`（共112页、约536万字节 PDF 二进制文件）。这是与每日雷达独立的按需验收脚本，不是全期12篇的生产覆盖，也没有审读回归表。正式PDF入口是期刊公开 `http://www.jryj.org.cn/CN/article/downloadArticleFile.do?attachType=PDF&id=1662..1667`（逐个实际页面发现并下载）。官网HTTPS证书仍错配，HTTP有传输完整性风险；不关闭TLS验证或使用代理/登录。原始PDF和全文不存 GitHub，只保存SHA、页数、可提取性等元数据。将来证书正确时优先恢复HTTPS；正文分析仍要人工/模型根据可核页码和表号独立证据进行。


### 2026-11-19 / 六篇 PDF 文件实际交付（覆盖此前只保存元数据的历史描述）

用户明确要求原始 PDF 而非验收日志，因此 [PR #16](https://github.com/lican1213/academic-research-radar/pull/16) / [PR #17](https://github.com/lican1213/academic-research-radar/pull/17) 为独立 PDF 验收任务加入 **`--zip-out` 单次交付模式**：Runner 下载六篇官网原始文件，与已验证的每篇 SHA-256 对比，通过才临时生成 ZIP 并以 **1日过期的 GitHub Actions Artifact** 交付；会话端取回后可单独提供6份 PDF 或 ZIP。最终成功 [run #44474347819](https://github.com/lican1213/academic-research-radar/actions/runs/44474347819)，Artifact `14505487442`，6/6 校验通过、合计112页，**已实际完成对话交付**；此前 [run #44473449505](https://github.com/lican1213/academic-research-radar/actions/runs/44473449505) 在第6篇临时超时且4分钟上限触发取消，不能当作通过。完整失败-修复-再验收过程见 MOC。

注意：以上只是固定的《金融研究》2026年第10期前6篇样例，**不是九刊通用自动全文获取**。日常研究雷达仍优先发现元数据，随后对高相关、公开可取得的原文按需核对。研究报告要将“题录/摘要”“原文已取得”“回归表与页码已逐项核验”分开；PDF 提取文字成功不能冒充学术证据验证。PDF 和提取全文绝不提交到 Git，允许时仅在用户明确要求交付的独立临时 Artifact 里短时传递原文，不建永久公众下载仓库。原有定时扫描、去重账本与候选筛选规则不变。


### 2026-11-19 / 新文章多出版方 PDF 真实验收

新文件 `pdf_candidate.py` + `tests/pdf_pilot_manifest.json` 是**审核后输入真实文章页与期刊、标题、可选确证 PDF URL** 的跨平台全文读取试验；复用此前 PDF 下载和 PyMuPDF 解析能力，不重新发明爬虫框架。官方站点支持普通 PDF 链接、玛格泰克 `citation_pdf_url`、经实网确认的期刊站内路径；上海财经大学期刊社案例还验证了文章页与静态 PDF 位于两个已核官方域名的情况。默认**不保存原始 PDF**，只产出文献证据状态 JSON，并且不增加任何周期任务。

[最终生产验收 #44478691394](https://github.com/lican1213/academic-research-radar/actions/runs/44478691394) 在代码SHA `e70d4ebc924cd8609ebc4e369f5c765c67a3d06f` 上完成：不同于前次《金融研究》固定六篇，《财经研究》政府知识产权支持与OFDI、华东师大学报跨境电商韧性、《世界经济》金融科技与FactSet国际供应链三篇均取得**真实完整 PDF**，且通过文件格式、中文正文、标题、页数与SHA256检验，**3/3 PASS**。完整失败日志、改进依据与文件哈希见 `MOC.md`。

适用边界：只是对3种真实出版方的测试，**没有证明九刊任何新文章都能下载**，也**没有审计任何回归表**。每日研究雷达仍按原频率和规则运行、只读独立判断；尚未自动把新候选传入该PDF试验。扩展到新期次须重新发现并验证文章PDF URL，不能用旧文章 ID 或凭DOI猜下载地址。


### 2026-11-19 / 同学 Fork 与独立研究配置

本项目已增加 [FORK_START_HERE](docs/FORK_START_HERE.md) 与 [ChatGPT 定时日报任务模板](docs/CHATGPT_DAILY_TASK_TEMPLATE.md)。上游仍保留原项目研究画像；同学只有在自己的 Fork 根目录提交 `radar_profile.json` 时，才切换其 Crossref/arXiv 关键词和 `RESEARCH` 粗筛配置。配置示例见 `radar_profile.example.json`。默认中文经济学九刊目录覆盖不变，选题个性化不自动新增其他中文期刊。

`fork_bootstrap.py` 由现有 `scan.yml` 首次在非上游仓库运行时调用，清空 Fork 从上游继承的 `seen.json`、`chinese_seen.json` 及旧 `latest`，写入 `data/fork_initialized.json`；只执行一次，后续保留同学自己的去重账本。GitHub 公开 Fork 的 scheduled Actions 默认禁用，同学必须在**自己的 Fork**显式启用并先手动运行，检查 `data/latest.json`、`research_profile.name`、工作流真实状态和提交读回。原仓库两次 GitHub 扫描、每日 ChatGPT 研究任务和旧数据不受影响。

此功能不代同学登录/授权 GitHub、创建 ChatGPT Tasks 或运行其私人账号。公开仓库中的研究画像、日志与题录对所有访问者可见，禁止存放私密稿件、个人 API 密钥或受版权保护的 PDF。仓库目前未指定开源许可证；公开 Fork 功能与正式版权许可不同。


### 2026-11-19 / Ponytail Fork 对抗式审计修复

独立 Fork 的自定义profile现在用稳定的 `research_profile.revision` 隔离关键词/查询版本的已见去重键。修改研究范围可恢复7天候选观察，恢复旧范围不重复推荐；不改变原 `P0—P4` 未配profile行为。复制来的异主仓库初始化标记、缺失仓库标识会让初始化失败而不是默默继承错误账本。英文关键词使用单词边界，拒绝重复关键词。只新增少量代码和对抗测试，更多细节见 `MOC.md`；这不意味着多用户共享账户系统已建成。同学仍须自行 Fork、启用 GitHub Actions 并创建自己的 ChatGPT 研究日报。


### 2026-11-19 / 九刊目录覆盖已恢复：文章级9/9，PDF仍按需核对

Ponytail 修复 [PR #26](https://github.com/lican1213/academic-research-radar/pull/26)、[#27](https://github.com/lican1213/academic-research-radar/pull/27)、[#28](https://github.com/lican1213/academic-research-radar/pull/28)、[#29](https://github.com/lican1213/academic-research-radar/pull/29)、[#30](https://github.com/lican1213/academic-research-radar/pull/30) 根治了官方 HTTP/HTTPS 入口错位、混合Latest页期次归属、以及国家哲社文献中心 `onclick=openDetail` 单篇链接未解析的问题。**正式 GitHub Runner 验收 [#44541276114](https://github.com/lican1213/academic-research-radar/actions/runs/44541276114) 成功**：9刊各自本次可见期次的文章级链接9/9，合计108篇；合并版本 CI 127项全通过，历史去重不重发。`data/latest.md` 独立显示 `article-level TOC` 和 `nonempty sources` 与可选RSS状态。

**重要：目录链接成功 ≠ 详情页内容已独立审核、PDF可下载、论文首发日期已核验，亦不保证九刊都是2026-11最新期。** 仍需检查期次的新鲜度：`经济研究`源见2026-09、`中国工业经济`源见2026-08、`管理世界`源见2026-11。三个NCPSSD直达详情链接HTTP200，但原始HTML无明文论文标题，`link_verified=false` 有意保留。CNKI RSS `degraded` 单独报告、不让备用源DNS故障伪装成9刊主目录失败。下轮研究报告如果要引用系数/机制必须真正查看 PDF 对应页和表；这个门与目录发现完全独立。MOC保留所有失败与成功 run、例外处理、对抗测试和数据契约。
