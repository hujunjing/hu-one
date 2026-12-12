# Naming rules（生物实体命名规范）

画错名字 = 给出错误论断。抽取实体时按此归一，并在 `spec` 里保留来源。

## 基因 vs 蛋白 vs RNA

- **基因 / RNA**：斜体（脚本 `italic: true` 或 `kind: gene/rna/mrna` 自动斜体）。
  例：*IL6*、*SOCS3*、*TNF*（mRNA 同样斜体）。
- **蛋白**：正体（不斜体）。例：IL-6、SOCS3、TNF-α。
- 人与小鼠基因写法不同（人全大写、鼠首字母大写），以材料为准，不要统一改。

## 物种前缀

- 材料有物种前缀（h/hu、m/mmu、sc 等）时**保留**，并在 `source` 注明物种；
- 混合物种比较时，每个实体写清物种，避免「同名基因不同物种」混淆。

## 同义名 / 旧名 / 别名

- 一个实体只用一个 `id`；同义名/旧名写进 **`aliases: [...]`**（渲染为节点下
  「aka: …」小字，并进 `data-map`），不重复建节点；
- 例：`id: "tnf"`，`label: "TNF-α"`，`aliases: ["TNF", "cachectin"]`，`source: 材料X`。
- 家族成员与复合物不混：`IKK 复合物 (complex)` ≠ `IKKα/IKKβ (protein)`
  ≠ `IKBKB (gene)`。

## 复合物 / 家族 / 细胞 / 区室

| kind | 例 | 形状/斜体 |
|-|-|-|
| `gene` / `rna` / `mrna` | *IL6*, *TNF* | 斜体 |
| `protein` | TNF-α, NF-κB p65 | 正体 |
| `complex` | IKK 复合物, NF-κB 二聚体 | 正体，**双边框**（区分复合物） |
| `family` | TNF 家族, Bcl-2 家族 | 正体，**虚线框**（区分家族） |
| `cell` | 巨噬细胞, T 细胞 | 正体 |
| `ligand` / `receptor` | TNF-α / TNFR1 | 正体，受体画在膜上 |
| `transcription_factor` | NF-κB, STAT3 | 正体，在核内发挥作用 |
| `kinase` / `enzyme` | IKK, JAK | 正体，标记催化功能 |
| `metabolite` | ATP, cAMP | 正体 |
| `compartment`（用 `groups` 表达） | 胞外/膜/胞质/核 | 区室框 |

> 脚本会据 `kind` 做区室一致性校验：`receptor` 须在 `membrane` 组、`ligand` 须在
> `extracellular` 组、`gene`/`rna`/`mrna` 须在 `nucleus` 组（仅当对应区室存在时）；
> `transcription_factor` 在 `cytoplasm`（失活态）或 `nucleus`（活化态）均可，只在它
> 落入胞外/膜/细胞器时告警。`gene`/`rna`/`mrna` 显式 `italic:false` 会告警。

## 权威命名与来源

- 实体 ID 优先用权威命名（HGNC/UniProt）；`source` 记录出处（材料页码/§/原文）。
- 同名异义（如「p53」既指基因又指蛋白）必须在 `kind` 区分，不能混成一个节点。
- 材料里拼写存疑时：照抄原文 + `confidence: uncertain` + 写入 `uncertainty`，
  **不要**自行「改正」成你记忆中的标准名。
