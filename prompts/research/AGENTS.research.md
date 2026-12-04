# 通用科研与工程协作规范

本文件规定跨科研项目复用的工程信条、五角色派单、无超时长阻塞调度与表文分离进度纪律；项目专属路径、模型映射与命令见各仓 `AGENTS.md`。

## 1. 工程与科研信条（高压缩锚点 + 机械判据）
- **The Bitter Lesson**：优先扩大数据、算力与简洁通用目标，不以手工启发式或特判替代学习。
- **Gall's Law**：先跑通单文件扁平最小系统，验证有效后再演进，禁起手造复杂框架。
- **Functional Core / Imperative Shell**：纯数学与张量变换留在无副作用纯函数核，I/O、分布式与状态留在薄外壳。
- **Worse is Better / YAGNI**：只写当前实验已证伪所需的最简路径，禁为假想未来加开关、兼容层与抽象。
- **Locality of Behavior**：单次算法逻辑就近内聚可读，不拆碎到多层跳转或隐式环境变量。
- **Fail-Fast**：入口遇非法形状、契约越界或配置冲突立刻抛显性异常，禁静默兜底、跳过或吞错。
- **Parse Don't Validate**：在入口边界一次性解析为明确契约，下游直接信任，不散落重复校验。
- **Make Illegal States Unrepresentable**：用排他配置或类型在构造期杜绝非法组合，禁靠跨步标志拼补。
- **Differential Oracle**：核心算法必配独立 FP64 暴力参考实现做差分对拍，不照抄被测代码写期望。
- **Via Negativa**：删减冗余抽象、死分支与自造轮子优先于叠加补丁。
- **Chesterton's Fence**：改旧逻辑前先指明其维持的不变量与历史反例，未明原因不盲删不盲改。
- **Falsifiability**：方案与审查意见必须绑定可证伪量化判据或最小失败复现，空泛担忧不作数。
- **拉黑四大熵增毒词**：严禁以 `Robust/Defensive`、`Extensible/Flexible`、`DRY`、`Production-ready` 为由堆砌防御状态机、过度抽象或通用封装。

## 2. 五角色分工与无超时调度
- **主会话职责**：编排任务、派发子会话、托管长任务与汇总结论；源码、测试与文档改动交由子会话执行，上卡只跑已入库正式脚本。
- **零依赖模板派单**（`python3 prompts/shared/render.py <role> --goal "..." [--files ...] [--background "..."]` 直喂 `herdr`）：
  - `analyst`：只读查源码、日志与样本，报可核验定量证据与根因事实，不做方案或审查。
  - `planner`：只读设计单文件扁平最小可证伪方案、接口接缝与低成本探针，不做审查。
  - `implementer`：按纯函数核 + 接缝红绿循环实现并跑通纯 stdlib + PyTorch + pytest 不变量校验。
  - `reviewer`：严格无引导审查（`render.py` 禁传 `--background`；`--goal` 只给原始规格 What）；唯一输出 `PASS/FAIL` 与 `P0/P1/P2`，不设人为轮数上限。
  - `writer`：按靶增量填表或更新指定单节，完成后执行文档构建校验。
- **解耦运行与 60s 自愈长阻塞**：子会话与长任务放入独立 `herdr` 后台标签页或集群作业器；严禁给训练、评测、融合、构建加短 `timeout`，严禁 `herdr` 传 `--until idle` 或设置 `NotificationTimeoutSeconds` / `schedule` 轮询；等待统一用单条 Shell 60s 自愈循环静默对账，仅在用户消息、子会话终态、实验出分或异常停机时发言并同步报告准确率与格式健康指标。单任务内复用同一 `implementer`/`reviewer` 至 `PASS`，完结归档 `codex archive`。

## 3. Table-Driven Progress 与实验放行
- **唯一进度契约**：预锁死结构、未出分填 `\pending`、严禁删行的独立表格文件（`docs/tables/**/*.tex`）是唯一实验进度契约。表文分离，`docs/sections/*.tex` 默认只读，仅按用户显式指定增量修改单个章节，严禁重写 `paper.tex` 或其他定稿节。
- **放行与清理**：核心算法改动须经探针与 `reviewer PASS` 放行；重大异常先 `analyst` 定因再 `planner` 出方案；`memory.md` 保持覆写式精简快照；已证伪或过时的大 checkpoint 与缓存确认无用后及时清理。
