# pet-create

纯自用，AI 生成的的，用来把 Shimeji 桌宠转换成 Codex pet 的工具。

这个文件夹里的 `create_pet.py` 可以把每一帧图片合成为 Codex pet 使用的 `spritesheet.webp`，并生成 `pet.json`。

## 输出格式

Codex pet 的图集尺寸是固定的：

- 图集尺寸：`1536x1872`
- 单元格尺寸：`192x208`
- 网格：`8` 列、`9` 行
- 每一行对应一种动作
- 每行没用到的格子会保持透明

动作行顺序和帧数如下：

| 配置 key | 行号 | 必需帧数 |
| --- | ---: | ---: |
| `idle` | 0 | 6 |
| `running-right` | 1 | 8 |
| `running-left` | 2 | 8 |
| `waving` | 3 | 4 |
| `jumping` | 4 | 5 |
| `failed` | 5 | 8 |
| `waiting` | 6 | 6 |
| `running` | 7 | 6 |
| `review` | 8 | 6 |

## 安装依赖

脚本需要 Pillow：

```bash
python3 -m pip install Pillow
```

## 使用方法

在 `pet-create` 目录下运行：

```bash
python3 create_pet.py example-config.json --output-dir dist
```

输出文件：

- `dist/spritesheet.webp`
- `dist/pet.json`

## 配置文件

配置文件必须是 UTF-8 JSON，并包含：

- `id`：写进 `pet.json` 的宠物 id
- `displayName`：显示名称
- `description`：描述
- `padding`：可选，控制每帧贴进 `192x208` cell 时保留多少透明边距
- `idle`、`running-right`、`running-left`、`waving`、`jumping`、`failed`、`waiting`、`running`、`review`：每个 key 都是图片路径数组

`padding` 可以写成一个整数：

```json
"padding": 12
```

也可以横向和纵向分开写：

```json
"padding": {
  "x": 12,
  "y": 16
}
```

## 图片缩放规则

每张输入图片不需要刚好是 `192x208`。

脚本会先根据 `padding` 算出可用区域，然后把图片按 contain 的方式放进可用区域：

- 图片会等比缩放到完整放入可用区域
- 不会裁切角色
- 最后贴到 `192x208` 的透明 cell 中

这适合输入帧尺寸不一致、但你希望每一帧角色都完整保留下来的情况。`padding` 越大，角色在 cell 里会越小，四周透明边距越明显。

## 路径规则

配置文件中的图片路径相对于 `create_pet.py` 所在目录。

macOS 风格路径可以：

```json
"frames/idle/00.png"
```

Windows 风格反斜杠也可以：

```json
"frames\\idle\\00.png"
```

CJK 文件名和目录名也支持，只要 JSON 文件保存为 UTF-8。
