# interview-evaluation

把面试录音、钉钉AI听记或面试描述整理为《素质面试评估》Word，录音另生成分角色逐字稿；也支持根据简历、应聘登记表及其照片辅助成稿。

原始录音先在本地转写、区分声音，再由AI结合面试场景和前后文判断谁是面试官、谁是候选人。能判断的直接处理，实在判断不清且影响评价时才询问使用者。

## 能做什么

| 输入 | 处理方式 | 主要输出 |
|---|---|---|
| 本地中文面试录音 | 本地转写、声音分组、AI角色判断与修正 | 分角色逐字稿、面试评价Word |
| 钉钉AI听记链接 | 读取完整逐字稿，结合摘要提取面试事实 | 面试评价Word |
| 已有面试记录或口头描述 | 按实际信息整理证据和评价 | 面试评价Word |
| 候选人简历、应聘登记表或其照片 | 一份或多份均可，结合岗位画像选维度、按材料写评价；结论统一“通过” | 面试评价Word |

评价固定包含专业层面、工作履历解析、素质层面、其他四个维度，沿用仓库中的公司模板。

## 何时办理

由使用者主动提出制作 HR 面试评估，先核对本人、岗位和实际面试轮次，再处理对应材料。同一人岗及轮次已有可用报告时先复用；需要修订则另存版本。自动轮询、面试通过和 EHR 状态变化不触发制作或派工，本技能不建立定时任务。业务部门 EHR 评价提醒由原招聘流程独立办理。

简历／登记表辅助成稿只核对本人和岗位，无需关注面试轮次，也不为此查询 EHR。制作前按本人、岗位及本次材料查已有辅助成稿，需要修订则另存版本。该场景结论统一写“通过”，成稿不增加材料来源说明；具体规则见 [简历与登记表成稿规则](references/resume-registration.md)。

## 在AI助手中使用

将完整仓库安装到支持 `SKILL.md` 的AI环境。Codex中安装后的技能名为 `interview-evaluation`，可以直接提出：

```text
使用 $interview-evaluation 处理这段中文面试录音，
自动判断双方角色，并生成分角色逐字稿和面试评价Word。
应聘岗位：电话销售。面试结论：通过。
```

岗位、姓名或结论以实际已知信息为准，不要照抄示例。也可以提供钉钉听记链接或已有面试记录。

简历／登记表场景示例：

```text
使用 $interview-evaluation，根据这份简历和应聘登记表照片，
生成销售代表的HR素质面试评估。
```

简历或登记表单独一份也可以。岗位画像优先使用使用者提供或指定的版本；没有时按岗位名称和通用素质方向参考，不建立复杂画像库，也不把岗位要求直接写成候选人的已有素质。

AI执行规则见 [SKILL.md](SKILL.md)，本地录音的详细步骤见 [本地音频流程](references/local-audio.md)。

## 安装本地音频环境

已验证的运行环境为 **Windows、Python 3.12、CPU**。仓库为私有仓库，需要使用获授权的GitHub账号克隆或安装。

Windows PowerShell示例：

```powershell
git clone https://github.com/neil-cai0211/interview-evaluation.git
cd interview-evaluation

$runtime = Join-Path $env:LOCALAPPDATA 'interview-evaluation'
python -m venv "$runtime\venv"
& "$runtime\venv\Scripts\python.exe" -m pip install -r requirements-audio.txt
```

首次运行会下载公开模型，后续复用缓存。本地音频流程使用PyAV解码，不需要另装系统ffmpeg。其他系统需要先选择匹配的PyTorch环境，尚未在本项目中完成验证。

如需让AI助手调用脚本时自动使用上述环境，可在技能根目录配置 `runtime.local.json`。Python路径填写本机真实的绝对路径，具体格式见 [运行环境说明](references/local-audio.md#运行环境)。该配置不提交到Git。

## 完整处理流程

1. **分人转写**：用SeACo-Paraformer识别中文，结合FSMN-VAD、标点模型和CAM++生成带时间戳的匿名说话人标签。
2. **AI判断角色**：结合自我介绍、岗位介绍、问答和声音分组，把标签对应到实际角色。候选人也会提问，不能只凭问号判断谁是面试官。
3. **处理疑点**：必要时比较疑点片段与其他声音参考。能确定的由AI修正；无法确定且影响评价时，才询问使用者。
4. **整理评价**：从候选人的回答和明确确认的信息中提取事实。专业写知识技能与关键不足，素质写有行为证据的性格、通用素质和价值观；履历保留必要经历事实，正文以简短判断为主，避免跨模块重复。
5. **生成Word**：基于原模板替换正文，检查结论高亮、字体、行距及最终页面。

角色判断和评价撰写由调用本技能的AI完成；运行转写命令本身只产生原始声音分组，不会自动完成整份评价。

### 手动运行转写

安装依赖后，可以先单独运行本地转写。以下录音与输出路径仅为示例，需要替换：

```powershell
& "$runtime\venv\Scripts\python.exe" scripts/transcribe_audio.py `
  "D:\面试材料\面试录音.m4a" `
  --output "D:\面试材料\本次输出" `
  --speakers 2 --device cpu
```

只在确定是两人面试时使用 `--speakers 2`。输出目录必须为空，脚本会拒绝覆盖已有结果。

后续由AI依据真实分组生成角色判断与评价数据，再运行 `apply_roles.py` 和 `build_evaluation.py`。数据格式和命令见 [本地音频流程](references/local-audio.md)。

## 输出与格式

正常交付为分角色逐字稿和面试评价Word。原始标签、角色修正依据及声音比较结果保留在获准工作目录，供后续追溯。

Word沿用 [assets/template.docx](assets/template.docx)：

- A4页面、微软雅黑正文、固定20磅行距，模块段前间距3磅。
- 姓名确认后写入标题并黄色高亮；未确认则省略。
- 结论仅写“通过／待定／不通过”，采用**黄色高亮、红色加粗**。
- 简历／登记表辅助成稿统一写“通过”；其他场景用户明确指定的结论优先，没有明确结论时按技能规则结合岗位匹配度给出判断。

## 评价怎么写

- **专业层面**：知识、技能、工具运用、专业方法与机制设计，专业不足也放在这里。如“善用AI提效与复盘”“风险应对设计深度不足”。
- **素质层面**：有行为证据支持的性格、行为习惯、责任心、自驱力、沟通协作等通用素质和价值观。技术方案不足归专业层面。
- **精简**：专业、素质、其他正文合计尽量300字以内，履历解析不计入。保留必要背景与关键短评，需要时补一个关键事实；必要内容允许适度超出，不硬截断。优势、需要关注的点通常各1—2项，无依据不凑点，同一能力、成绩或事例不在多个模块反复展开。
- **其他**：性别、年龄、婚育情况、籍贯、现住址及距离情况、期望薪酬，有明确表述的写，未表述的直接省略，不追问补齐或推断；全部未表述时省略此栏。
- **证据边界**：不从地域偏好、成绩或一次回答卡顿直接推导“稳定性好”“功利”等结论。

有历史评估样例时，可参考其简短判断和信息取舍；不套用其中的候选人事实或结论，旧分类与新要求冲突时以新要求为准。

具体归类和写法见 [评价分类与精简标准](references/evaluation-writing.md)。其中提供素质评价的思考维度，按岗位和面试内容选择参考，不逐项填写或套用固定评语。

## 信息边界

- 不编造姓名、学历、任职时间、薪资等信息；无法核实的硬信息省略。
- 招聘方介绍的工资、制度和岗位要求，不能写成候选人的薪资、经历或已有能力。
- 区分声音分组、角色判断与真实姓名。能分清两组声音，不代表已经确认姓名用字。
- 短句、插话和重叠语音可能错分；声音相似度不是正确概率，必要时结合整句和前后文判断。
- 音频识别和声音聚类在本地运行，不调用额外的云端转写或润色服务。角色判断及评价由调用本技能的AI完成，文本的数据处理范围取决于该AI运行环境。
- 录音、候选人资料、模型缓存和实际输出放在代码目录之外，并遵守资料所在环境的权限要求。

## 仓库内容

| 路径 | 用途 |
|---|---|
| [SKILL.md](SKILL.md) | AI使用入口与评价规则 |
| [references/local-audio.md](references/local-audio.md) | 环境配置、角色判断数据格式和详细命令 |
| [references/evaluation-writing.md](references/evaluation-writing.md) | 专业/素质分类、精简、去重与证据边界 |
| [references/resume-registration.md](references/resume-registration.md) | 简历、登记表及照片辅助成稿，岗位画像参考与结论规则 |
| [scripts/transcribe_audio.py](scripts/transcribe_audio.py) | 本地中文转写与匿名分人 |
| [scripts/compare_speakers.py](scripts/compare_speakers.py) | 声音疑点辅助比对 |
| [scripts/apply_roles.py](scripts/apply_roles.py) | 应用AI角色判断，保留原始标签与修正依据 |
| [scripts/build_evaluation.py](scripts/build_evaluation.py) | 填充Word模板并固定结论高亮 |
| [requirements-audio.txt](requirements-audio.txt) | 已验证的本地音频依赖组合 |
| [tests/test_workflow.py](tests/test_workflow.py) | 角色修正、未决项处理及模板格式测试 |

## 验证范围

已用一段完整的双人中文面试录音跑通本地分人、AI角色判断、疑点修正和Word生成，并检查最终页面。自动测试覆盖角色修正、原始标签保留、未决项处理和结论高亮。

运行自动测试：

```powershell
& "$runtime\venv\Scripts\python.exe" -m unittest discover -s tests -v
```

这些检查不代表对所有录音的准确率保证。不同口音、多人面试和重叠发言的效果需要结合实际录音验证。

本地中文分人流程参考 [audio-transcriber](https://github.com/zxkane/audio-transcriber)，使用 [FunASR](https://github.com/modelscope/FunASR) 及其相关模型。各依赖和模型许可按原发布方执行。
