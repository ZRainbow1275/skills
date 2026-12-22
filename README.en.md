<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/brand/header-dark.svg">
  <img src="assets/brand/header-light.svg" alt="Fang Han · Skills" width="100%">
</picture>

<p align="center">
  <a href="README.md">简体中文</a> &nbsp; / &nbsp; <strong>English</strong>
</p>

<p align="center">Reusable AI skills for everyday work.</p>

<p align="center">
  <a href="#categories">Categories</a> &nbsp; · &nbsp;
  <a href="#skills">Skill catalog</a> &nbsp; · &nbsp;
  <a href="#previews">Previews</a> &nbsp; · &nbsp;
  <a href="#maintain">Contribute</a>
</p>

<a id="categories"></a>

## Browse by field

<table>
<tr>
<td width="600" valign="top">
  <sub>01 / LEGAL</sub><br>
  <h3><a href="skills/legal/">Legal &amp; Compliance →</a></h3>
  <p>Find laws and case law, assess compliance, and draft legal documents.</p>
</td>
<td width="600" valign="top">
  <sub>02 / DEVELOPMENT</sub><br>
  <h3><a href="skills/development/">Technology &amp; Development →</a></h3>
  <p>Develop, debug, deploy, and automate software.</p>
</td>
</tr>
<tr>
<td width="600" valign="top">
  <sub>03 / OPERATIONS</sub><br>
  <h3><a href="skills/operations/">Business &amp; Product Operations →</a></h3>
  <p>Analyze competitors, plan campaigns, support growth, and improve workflows.</p>
</td>
<td width="600" valign="top">
  <sub>04 / INVESTIGATION</sub><br>
  <h3><a href="skills/investigation/">Company Investigations →</a></h3>
  <p>Verify companies, ownership, key people, and product operations.</p>
</td>
</tr>
<tr>
<td width="600" valign="top">
  <sub>05 / RESEARCH</sub><br>
  <h3><a href="skills/research/">Academic Research →</a></h3>
  <p>Review literature, design studies, write papers, and prepare research proposals.</p>
</td>
<td width="600" valign="top">
  <sub>06 / PUBLISHING</sub><br>
  <h3><a href="skills/publishing/">Writing &amp; Publishing →</a></h3>
  <p>Write, edit, format, and publish content across platforms.</p>
</td>
</tr>
<tr>
<td width="600" valign="top">
  <sub>07 / DESIGN</sub><br>
  <h3><a href="skills/design/">Design &amp; Visuals →</a></h3>
  <p>Create covers, illustrations, infographics, and interactive presentations.</p>
</td>
<td width="600" valign="top">
  <sub>＋ / CONTRIBUTE</sub><br>
  <h3><a href="docs/maintenance.en.md">Add or update a skill →</a></h3>
  <p>Share the skill files and their purpose. Let an AI agent organize and commit them.</p>
</td>
</tr>
</table>

<a id="skills"></a>

## Skill catalog

| Category | Skill | What it does | Output |
| --- | --- | --- | --- |
| [Company Investigations](skills/investigation/) | [Company Background Investigation](skills/investigation/company-background-investigation/SKILL.md) | Verify company identities, key people, ownership, funding, and product operations to support employment, partnership, and investment research. | Offline interactive HTML, four relationship views, structured research data, and an evidence manifest |

### What's new in Company Background Investigation 2.0

1. Search more Chinese platforms, including Xiaohongshu, WeChat Official Accounts, Zhihu, Toutiao, Qichacha, and Tianyancha.
2. Three new views make it easier to see how companies are connected: Map (版图), Cross-section (剖面), and Trace (轨迹).
3. The revised investigation SOP specifies what to investigate and how to report findings from original documents.
4. The getting-started guide is easier to follow.
5. Extend the workflow with MCP tools and other Skills.

**Getting started**: Specify the target companies, the purpose of the investigation, and how many unique full-text documents to collect per company. To search Chinese platforms, use search tools or MCP connections authorized by your host. To run `collect` or `resume`, install the companion Skill `research-cn-platforms` separately and sign in where required. You can review existing files directly. See the [setup guide](skills/investigation/company-background-investigation/references/runtime-adapters.md).

<a id="previews"></a>

## Previews

### [Company Background Investigation](skills/investigation/company-background-investigation/SKILL.md)

In the Map view (版图), follow the ownership link from Zhuhai’s state assets regulator to Huafa Group. Switch to Trace (轨迹) to compare Guo Jin’s roles at Huafa Group and Advanced Fiber Resources (光库科技).

[![Huafa Group Map showing ownership, management roles, and related companies](assets/previews/company-background-investigation.png)](skills/investigation/company-background-investigation/SKILL.md)

[Browse the 2.0 reports](https://research.zrainbow1257.com/): [Huafa Group](https://research.zrainbow1257.com/reports/huafa-group/) · [Dreame Technology](https://research.zrainbow1257.com/reports/dreame/)

Earlier reports: [DeepSeek](https://research.zrainbow1257.com/reports/deepseek/) · [Tipsy](https://research.zrainbow1257.com/reports/tipsy/) · [MiniMax](https://research.zrainbow1257.com/reports/minimax/)

<a id="maintain"></a>

## Add & maintain

Share a skill folder, ZIP, or `SKILL.md` with an AI agent, along with the repository link. Follow the maintenance guide to organize the files, update both catalogs, and commit the changes.

[Add, update & transfer →](docs/maintenance.en.md) &nbsp; · &nbsp; [Agent instructions](AGENTS.md)

## Thanks

Thanks to the [Linux Do](https://linux.do) community for its help.
