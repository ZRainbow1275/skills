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
  <a href="#updates">Updates</a> &nbsp; · &nbsp;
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
| [Business & Product Operations](skills/operations/) | [Industry Intelligence](skills/operations/build-industry-intelligence/SKILL.md) | Track product growth, competitor activity and user needs across markets, then check each finding against its original sources. | Interactive weekly reports in offline HTML, data tables, SVG charts and a source index |
| [Company Investigations](skills/investigation/) | [Company Background Investigation](skills/investigation/company-background-investigation/SKILL.md) | Verify company identities, key people, ownership, funding, and product operations to support employment, partnership, and investment research. | Offline interactive HTML, four relationship views, structured research data, and an evidence manifest |

<a id="updates"></a>

## Release notes

### Industry Intelligence · First release

- **2026-12-24**　Start with “I want to study the passenger car industry.” The skill asks which market and period to cover, what decision you face and how many distinct documents to read in full. It then prepares a weekly, monthly or in-depth report. See [example prompts](skills/operations/build-industry-intelligence/references/prompts.md).

### Company Background Investigation · Release timeline

- **2026-12-23**　[**2.0**](https://github.com/ZRainbow1275/skills/commit/5636a03bed16a83f585022e54e9ee7c6642a58ab)　Expanded search across Chinese platforms, introduced a 12-step due diligence workflow and added four linked views. The release includes interactive reports on Huafa Group and Dreame Technology.
- **2026-11-17**　[**1.0**](https://github.com/ZRainbow1275/skills/commit/9176067303da20996ac3057f71da173de799f5d2)　The first release included offline interactive reports, relationship graphs, structured data and evidence manifests, with examples covering DeepSeek, Tipsy and MiniMax.

### 2.0 · Twelve upgrades

| Area | What changed |
| --- | --- |
| **01 Search in China** | Added 16 platform and source configurations covering Xiaohongshu, WeChat Official Accounts, Zhihu, Toutiao, Qichacha, Tianyancha and other sources. |
| **02 Setup and cost control** | Confirm the scope, target companies and number of full-text documents to review per company before collection begins. This sets the search budget. |
| **03 Due diligence SOP** | The 12-step workflow adds cross-checks, investigation from the counterparty’s perspective, review of outliers and evidence tracking. |
| **04 Data visualization** | Four linked views — Map, Cross-section, Trace and Network — complement the original free-form graph with draggable nodes. |
| **05 Industry-specific research** | Report sections adapt to business models including manufacturing, software, investment, real estate, aquaculture and land leasing. |
| **06 Products and teams** | A dedicated Business & Teams section below the relationship graph covers products, channels, key people, career histories and organizational changes. |
| **07 Issues and cases** | Trace each issue from its origins through responses and recent developments. See where sources disagree and what to check next. |
| **08 Financial analysis** | Added waterfall charts, underlying figures, reproducible calculations, breakdowns of operating variances and scenario analysis. |
| **09 Original evidence** | Inspect full report pages, cropped details and highlights. Enlarge images and jump to the cited passage. |
| **10 UI and UX redesign** | Redesigned company homepages with brand imagery, reusable controls, mobile layouts, keyboard navigation and a consistent visual hierarchy. |
| **11 MCP and tool integrations** | Connect through MCP, the CLI, APIs or OpenCLI, subject to each platform’s permissions. |
| **12 Engineering and branding** | Added scripts, tests, examples, acceptance criteria and consistent Fang Han Skills attribution. |

**Try the four views**: Huafa Group’s [Map](https://research.zrainbow1257.com/reports/huafa-group/read/?view=board#network) and [Cross-section](https://research.zrainbow1257.com/reports/huafa-group/read/?view=slice#network) · Dreame Technology’s [Trace](https://research.zrainbow1257.com/reports/dreame/read/?view=trace#network) and [Network](https://research.zrainbow1257.com/reports/dreame/read/?view=net#network)

**Getting started**: Specify the target companies, purpose, scope and number of unique full-text documents to review per company. You can review existing files directly. See the [12-step due diligence SOP](skills/investigation/company-background-investigation/references/deep-investigation-sop.md).

**Chinese platform access**: Use search tools or MCP connections authorized by your host. To run `collect` or `resume`, install the companion Skill `research-cn-platforms` separately and sign in where required. See the [setup guide](skills/investigation/company-background-investigation/references/runtime-adapters.md).

<a id="previews"></a>

## Previews

### [Industry Intelligence](skills/operations/build-industry-intelligence/SKILL.md)

In *China Passenger Car Weekly*, switch the model heatmap between sales volume and growth, then open the source library (原件馆) to check the original tables. In *AIRP Industry Weekly*, compare install growth and revenue estimates, then examine four Tipsy ads.

[![China Passenger Car Weekly: key findings and waterfall charts for retail and wholesale sales](assets/previews/build-industry-intelligence.png)](skills/operations/build-industry-intelligence/SKILL.md)

The skill can produce offline reports. These two public issues are available online only:

[China Passenger Car Weekly (14–20 Dec 2026)](https://research.zrainbow1257.com/reports/auto-20261220/) · [AIRP Industry Weekly (30 Nov–6 Dec 2026)](https://research.zrainbow1257.com/reports/airp-weekly-20261206/)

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

<a id="support"></a>

## Support & community

I’m developing my own brand and have set up a WeChat group for friends who’ve been following my work and watching me grow.

I’ll personally curate what I share and look after the discussions. I hope you’ll find thoughtful, original perspectives here and feel comfortable sharing a different point of view.

If you’d like to join, search for my WeChat ID **`niceday1257`** or scan the QR code below to add me as a friend. Let me know you’re interested, and I’ll invite you to the group.

<img src="assets/wechat.jpg" alt="Scan to add me as a friend on WeChat. WeChat ID: niceday1257" width="260">
