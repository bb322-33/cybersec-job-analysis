# data/external/ —— 公开数据集放置目录

本目录用于存放你**自行下载**的第三方公开招聘数据集。仓库默认不分发这些文件
（体积较大，且各数据集许可/使用条款不同）。代码只做本地格式转换，不代替下载。

## 推荐来源（课程研究使用，引用时注明来源与许可）

1. **ModelScope 数据集 `mungeryang/boss_zhipin`**：BOSS 直聘互联网领域岗位描述（CSV，
   页面标注开源协议 Apache-2.0）
   - 地址：<https://www.modelscope.cn/datasets/mungeryang/boss_zhipin/>
   - **下载方式（2026-12-27 核实）：该数据集开启“申请制下载”**——需登录 ModelScope 社区账号、
     勾选接受协议并提交申请，经数据集作者审核通过后才能下载；作者可获取申请者的用户名/手机号/邮箱。
     请用本人信息申请，不要让他人代申请或绕过访问控制。
   - 合规提示：该数据集为第三方爬取并发布，仅可在课程研究/学术语境下使用；
     不要据此重新抓取 BOSS 直聘，不要商用，不要尝试重新识别个人信息。
   - 下载后若为多个 CSV，可全部放入本目录并在 `config/sources.yaml` 配置多个 dataset 项，
     或合并为一个 CSV。
2. **阿里云天池数据集 221302《岗位数据》**：5000 条结构化岗位（jobs.csv）
   - 地址：<https://tianchi.aliyun.com/dataset/221302>
   - 注意：以结构化字段为主，若不含 JD 正文，只能用于薪资/城市/学历统计，
     技能抽取需配合含岗位描述的数据集。

## 使用步骤

1. 下载 CSV/Excel 放入本目录，例如 `data/external/boss_zhipin.csv`；
2. 打开 `config/sources.yaml`，把对应 `external_datasets` 项的 `enabled` 改为 `true`，
   并按真实表头核对/修改 `column_map`（不填时按候选列名自动识别）；
3. 运行：

   ```powershell
   python scripts/01_collect.py --source external
   python scripts/02_clean.py
   ```

4. 检查 `data/processed/cleaning_report.json` 与 `jds_clean.csv` 前 20 行，确认列映射正确。

## 合规红线

- 仅用于课程学习与研究，**禁止商用**；
- 保留数据集原始来源、作者与许可声明；
- 数据中若出现手机号、邮箱等个人信息，清洗步骤会自动脱敏；请勿在报告中还原；
- 若课程要求“采集不少于 200 条”，优先使用合规数据源（公开数据集、企业官网公开招聘页、
  学校就业信息网、政府公共招聘服务平台），并在报告中如实写明采集方式与 robots/协议核查过程。
