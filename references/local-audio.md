# 本地面试音频流程

本流程仅在使用者明确要求制作 HR 面试评估后运行。先按主技能核对本人、岗位、实际轮次及本轮材料，检查已有成品；业务通过、EHR 状态或定时检查不触发本流程。

## 运行环境

四个音频模型与 FunASR/CAM++ 的组合来自已实际验证的 [audio-transcriber](https://github.com/zxkane/audio-transcriber) 中文模式；本技能提供适用于面试的原生Python适配，不依赖其Linux安装脚本、云端润色或性别分类。模型及框架许可按各自发布方执行。

已验证Windows CPU。依赖见 `requirements-audio.txt`，在独立环境安装，不能修改系统Python：

```text
python -m venv <运行目录>/venv
<venv-python> -m pip install -r <skill>/requirements-audio.txt
```

其他系统先按PyTorch官方说明选择匹配的CPU/GPU轮子。本机已有运行环境时复用。首次需下载公开模型；处理录音的计算在本地执行。

可在技能根目录放本机 `runtime.local.json`，脚本会自动转到指定Python；该文件被Git忽略，不能携带到别人的环境：

```json
{"python":"<venv-python绝对路径>","model_cache":"<公开模型缓存绝对路径>"}
```

`model_dirs`可选，键为脚本 `MODEL_IDS` 中的完整模型ID，值为已下载的模型目录。不存在的配置路径会报错，不能默默换成其他模型。运行环境、缓存、录音和输出都放技能代码目录之外；来源在受限区时遵守该资料的存放边界。

## 分人转写

```text
python <skill>/scripts/transcribe_audio.py <录音> --output <新输出目录> --speakers 2 --device cpu
```

只在场景确为两人时指定2；多人场景按上下文设置，人数不清时先省略，不为普通两人面试反复询问。脚本用PyAV解码并核对时长，无需系统ffmpeg；原录音不改动。非空输出目录会拒绝覆盖。

输出 `segments.raw.json`、`transcript.raw.md`、`audio-16k.wav`。原始说话人ID只是本段录音内的声音分组，不是真实姓名。没有逐句标签/时间戳时脚本报错，不把缺失标签默认为同一个人。

## AI判断与角色修正

由当前AI读取全段对话，先用开场和明确的自述/岗位介绍建立整组映射，再检查中段与结尾是否一致。不要把“问问题的人”固定为面试官；候选人也会问工资、班次和转正条件，面试官也会复述候选人说的话。

有冲突先看前后文；必要时补充声音比对：

```text
python <skill>/scripts/compare_speakers.py --audio <输出目录>/audio-16k.wav --raw <输出目录>/segments.raw.json --start 120.0 --end 123.0 --output <新声音比对JSON>
```

该工具从每组其他较长语段选取参考片段，输出疑点与各组的余弦相似度。不能把相似度当作概率或独立准确率，极短尾音尤其要结合整句和相邻发言。

综合证据能判断的直接修正。无需让用户确认每段角色，也不默认发一份疑点清单要求用户回听。只有AI确实无法判断且影响评价时，才附具体时间段问一个问题；不影响评价的短插话可标记，避免用于判断候选人。

AI按以下格式写 `roles.json`，不在脚本里用简单问号规则代替场景判断：

```json
{
  "speaker_roles":{"0":"面试官","1":"候选人"},
  "mapping_reason":"根据开场提问、自我介绍及全段声音分组作出整组映射。",
  "overrides":[
    {"segment_id":12,"speaker_id":1,"reason":"该尾音接在候选人的完整问句后，前后文与声音比较均支持候选人。"}
  ],
  "unresolved":[]
}
```

`segment_id`必须来自本次原始结果，不能照抄示例12；无需修正时 `overrides` 为空。真正未决项格式为 `{"segment_id":12,"reason":"具体仍不清楚的原因","affects_evaluation":true}`。只在确实影响评价时将该字段设为true。

```text
python <skill>/scripts/apply_roles.py --raw <原始JSON> --decisions <roles.json> --output <新角色输出目录>
```

输出 `segments.roles.json`和`transcript.roles.md`。所有原始标签保留在`raw_speaker_id`，已修正段附依据。`needs_user_input`只提示确实影响评价的未决项，不是要求正常流程都停下来确认。

## 评价数据与Word

只把候选人的事实与有依据的面试分析写入评价，不能把招聘方介绍的工资当成候选人当前薪资，或把岗位要求当成已具备能力。数字、人名、公司名无法核实则省略；判断角色不等于确认姓名。内容归类与精简按 [评价分类与精简标准](evaluation-writing.md) 执行：专业不足写在 professional；strengths/weaknesses 只写素质层面的判断，不设最低条数。

```json
{
  "position":"示例岗位",
  "name":"",
  "name_confirmed":false,
  "conclusion":"通过",
  "professional":"来自面试证据的简短知识技能描述，必要时写关键专业不足。",
  "histories":["有来源的时间、公司、岗位等必要经历事实。"],
  "strengths":["有行为证据支持的简短素质优势。"],
  "weaknesses":[],
  "other":"性别、年龄、婚育情况、籍贯、现住址及距离情况、期望薪酬中已明确表述的内容。"
}
```

示例文本不能进入真实交付；缺失项可为空或省略，不为凑满模板补造事实。`other`只记指定范围内已表述的内容，未表述的项直接省略，不逐项追问补齐；全部未表述时留空或省略该字段。`professional`、`strengths`、`weaknesses`、`other`合计尽量300字以内，`histories`不计入；必要时可以超出，不硬截断。姓名只有 `name_confirmed=true` 才写入标题。用户明确给出的结论优先；否则按技能正文的匹配度判断规则处理。

```text
python <skill>/scripts/build_evaluation.py --content <评价JSON> --output <新Word路径>
```

生成器返回`length_summary`，按上述内容字段的非空白字符估算（含标点，不含标题和履历），供AI核对300字软目标；该估算不等同于Word的精确字数，`over_target`只是提示，不会阻止生成或删除内容。

沿用模板的页面、段落和字体；标题结论始终黄色高亮、红色加粗。脚本结构校验后仍须渲染检查版式；Windows可使用本机Word后台导出PDF再渲染，其他环境使用可用的documents渲染工具。

正常交付为分角色转写稿和评价Word。原始JSON、声音比对和角色修正记录留在同一获准工作目录供追溯，不把调试步骤塞进评价正文。
