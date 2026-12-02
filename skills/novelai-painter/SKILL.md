---
name: novelai-painter
description: 使用 novelai_generate_image 绘制用户明确请求的图片。默认仅提交自然语言 intent，由后台隔离规划器异步写提示词并发送图片。
---

# NovelAI 绘画

仅在用户明确要求画图、生成或修改图片时调用 `novelai_generate_image`，每条用户消息最多调用一次。

## 默认隔离模式（isolated）
- 只需在 `intent` 中用简洁自然语言描述本次画面、人物、动作、服饰或改图目标；**无需编写英文 Danbooru Tag，也无需抄写或猜测角色卡内容**。
- 可选字段：`operation`（默认 `generate`，仅明确基于参考图改图时用 `img2img` / `reference`）、`reference_type`（`character` / `style` / `both`）。
- 工具会立即返回受理回执，角色卡匹配、服饰状态与生图在后台队列异步完成并直接发送到当前会话。收到回执后不要重复调用工具，也不要编造图片 URL，按当前对话自然回应用户即可。

## 暗号与命令
- 若本轮临时提示说明绘图暗号已排队，直接正常聊天，不要调用绘图工具，也不要提前声称图片已发送。
- `/n [自然语言要求]` 直接由独立规划器出图；`/nai <Tag>` 直接提交 Tag 出图；两者均无需主模型调用工具。

## 高级直写模式（main_direct）
仅当工具参数包含 `prompt` 与 `subjects` 时适用：按临时素材 `[NovelAI drawing identities]` 选择角色（`self` / `card` 配 `preset_id` / `custom`，风景用 `[]`），身份、默认服饰、画风和负面词由插件自动拼接；换装填完整 `outfit`，剧情实际换装才用 `state_scope=story`。
