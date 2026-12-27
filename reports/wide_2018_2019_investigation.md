# Investigation of 2018 & 2019 `wide` AI-Labeled Scenes (Pre-PR5 Check)

> **PROVENANCE & LABEL-FREEZE NOTICE (ADR-005):** All 13 scenes below carry **provisional 5-round AI consensus labels** (`source=ai_consensus_5round`, `data/label_pack/labels_ai.csv`, SHA-256 `4a751bac0d61a9bf531be4f75b6adb762d4a6f79538ef0e10031a7e3b3de241e`). **No labels were modified** during this check. These are visual AI labels, not laboratory truth.

Local visual review boards (gitignored, generated from unmodified label-pack chips):
- `data/review/wide_board_2018_vs_ref2026.png` — All 4 Summer 2018 `wide` scenes + 2 April 2026 event reference scenes (`2026-04-05`, `2026-04-07`).
- `data/review/wide_board_2019.png` — All 9 Winter–Spring 2019 `wide` scenes (`2019-01-29` through `2019-04-04`).

---

## 1. Executive Summary

The 13 non-2026 `wide` scenes split cleanly into **two distinct seasonal/hydrological regimes**:

1. **Winter–Spring 2019 (9 scenes: 8 in Jan–Feb 2019 + 1 on 2019-04-04) — Consistent with heavy seasonal rainfall and regional pollution/flood reports (not verified per scene):**
   - **Rainfall:** Heavy cumulative rain across the Hamrin basin (**454.6 mm** from Nov 2018 to Apr 2019, 30 days >= 5 mm), including **43.8 mm in two days (27–28 Jan 2019)** immediately before the `2019-01-29`..`2019-02-23` cluster, and **89.7 mm over 17 days (124.8 mm over 30 days)** right before `2019-04-04`.
   - **Regional/weekly pollution & flood reports (context, not per-scene ground truth):**
     - **Weekly report overlap (Feb 2019):** Human Rights Watch (*Basra is Thirsty*, 22 July 2019) cites the Iraqi Ministry of Health and Environment's **Second (8–14 Feb 2019) and Third (15–21 Feb 2019) Weekly Water Quality Reports**, which reported a sharp rise in organic pollutants, fecal coliform, and pathogenic bacteria in the Tigris, linking it to **rain and flooding sweeping accumulated contaminants from the Al-Rustamiyah sewage treatment plant into the Diyala and Tigris rivers near Baghdad, Wasit, Maysan, and Basra**. These weekly regional bulletins are consistent with the February 2019 `wide` cluster, but do **not** verify each individual Sentinel-2 overpass date.
     - **Regional flood overlap (early Apr 2019):** OCHA Iraq Floods Updates (3 & 10 Apr 2019) and Baghdad Today (5 Apr 2019) report Diyala dams near/above capacity, with **Lake Hamrin exceeding design capacity by 330 million m³** on 5 April 2019 (1 day after the `2019-04-04` scene). Again, this provides regional hydrological context consistent with the scene rather than per-scene water-quality verification.
   - **Visual check:** All 9 scenes visually show a wide dark plume extending from the Diyala River across most or all of the downstream Tigris width (unanimous 5/5 AI consensus on 8 of 9 scenes; 4/5 on `2019-01-29`).
   - **Important distinction:** No documented mass fish-kill report in Wasit was found for Feb–Apr 2019; April 2026 remains the only documented Wasit mass fish-kill event (PRD P10), and none of the 9 2019 scenes are verified per scene by local laboratory measurements.

2. **Summer 2018 (4 scenes: `2018-07-18`, `2018-08-02`, `2018-08-05`, `2018-08-10`) — Zero-rain drought regime + R135 sunglint:**
   - **Rainfall:** **0.0 mm** at both Hamrin and the confluence across the prior 30 days (Jun–Aug 2018 total = `0.4 mm`; local daytime max temperature `41.2–45.6 °C`).
   - **Documented context:** Severe Iraq-wide drought and historic low Tigris flows in July–August 2018 (Al Jazeera 3 Aug 2018; UNICEF SitRep July 2018), alongside chronic Baghdad/Diyala sewage pressure (Save the Tigris Apr 2018; Springer Applied Water Science May 2018). **No documented acute Diyala-Tigris pollution incident or Wasit fish kill was found for July–August 2018** (Iraq's acute Jul–Aug 2018 water crisis was in Basra, and the 2018 mass fish kill occurred later in late Oct–Nov 2018 primarily on the Euphrates/Babil plus Kut and north of Baghdad).
   - **Visual check:** Two scenes (`2018-08-05`, `2018-08-10`, orbit `R135`) show **strong directional specular sunglint** along the east–west upstream Tigris reach (`up_br=1611.5`, `1106.5`) while the northeast–southwest downstream reach is not glinted, inflating the contrast ratio (`dn/up=0.540`, `0.398`). The other two (`2018-07-18`, `2018-08-02`, orbit `R092`) show very narrow, dark drought-summer water (`up_br=622`, `661`) with darkening concentrated along the east bank below Diyala. All four had 4/5 AI votes (none unanimous 5/5).

---

## 2. Scene-by-Scene Metrics & Rainfall Context

Hamrin rainfall is read from `data/tpw.db` (`rain_day`, ERA5 archive at `34.12N, 44.97E`). Local confluence rainfall and max temperature (`Tmax`) are auxiliary context from the cached ERA5 confluence series (`33.22N, 44.51E`).

| Date | Scene ID | Chip | Orbit | AI Votes | `up_br` | `dn_br` | `dn/up` | `rz_dark` | Hamrin 7d / 17d / 30d / 60d (mm) | Conf. 17d (mm) / Tmax | Regime / Visual Note |
|---|---|---|---|---|---:|---:|---:|---:|---|---|---|
| `2018-07-18` | `S2B_38SMB_20180718_1_L2A` | `chip_088` | `R092` | `4/5` (`narrow:1`) | 622.0 | 421.0 | 0.677 | 2.935 | `0.0 / 0.0 / 0.0 / 0.9` | `0.0 / 43.7 °C` | Dry drought; dark low-flow river |
| `2018-08-02` | `S2A_38SMB_20180802_1_L2A` | `chip_004` | `R092` | `4/5` (`narrow:1`) | 661.0 | 454.8 | 0.688 | 2.829 | `0.0 / 0.0 / 0.0 / 0.0` | `0.0 / 41.2 °C` | Dry drought; dark low-flow river |
| `2018-08-05` | `S2A_38SMB_20180805_0_L2A` | `chip_195` | `R135` | `4/5` (`narrow:1`) | 1611.5 | 870.0 | 0.540 | 4.239 | `0.0 / 0.0 / 0.0 / 0.0` | `0.0 / 45.6 °C` | Dry; **strong UP E–W sunglint** |
| `2018-08-10` | `S2B_38SMB_20180810_1_L2A` | `chip_186` | `R135` | `4/5` (`unc:1`) | 1106.5 | 440.5 | 0.398 | 5.590 | `0.0 / 0.0 / 0.0 / 0.0` | `0.0 / 42.9 °C` | Dry; **strong UP E–W sunglint** |
| `2019-01-29` | `S2A_38SMB_20190129_0_L2A` | `chip_104` | `R092` | `4/5` (`narrow:1`) | 875.0 | 515.0 | 0.589 | 3.776 | `44.5 / 62.7 / 67.8 / 170.9` | `53.8 / 16.6 °C` | Right after 27–28 Jan storm (43.8 mm) |
| `2019-02-03` | `S2B_38SMB_20190203_0_L2A` | `chip_073` | `R092` | `5/5` | 858.0 | 218.5 | 0.255 | 6.956 | `27.0 / 45.6 / 66.3 / 141.6` | `41.2 / 15.3 °C` | Full-width black Diyala plume |
| `2019-02-06` | `S2B_38SMB_20190206_0_L2A` | `chip_002` | `R135` | `5/5` | 1383.0 | 327.0 | 0.236 | 7.129 | `0.7 / 45.5 / 63.5 / 104.7` | `41.2 / 18.9 °C` | Full-width black Diyala plume |
| `2019-02-13` | `S2B_38SMB_20190213_0_L2A` | `chip_072` | `R092` | `5/5` | 981.5 | 625.0 | 0.637 | 3.316 | `16.4 / 43.4 / 70.1 / 120.5` | `49.6 / 16.7 °C` | Inside MoHE 8–14 Feb report window |
| `2019-02-16` | `S2B_38SMB_20190216_0_L2A` | `chip_171` | `R135` | `5/5` | 1017.0 | 417.2 | 0.410 | 5.474 | `26.0 / 39.5 / 84.4 / 127.7` | `26.3 / 15.0 °C` | Inside MoHE 15–21 Feb report window |
| `2019-02-18` | `S2A_38SMB_20190218_0_L2A` | `chip_124` | `R092` | `5/5` | 1001.2 | 466.5 | 0.466 | 4.944 | `24.8 / 41.9 / 86.7 / 124.8` | `29.7 / 15.6 °C` | Inside MoHE 15–21 Feb; partial clouds NW |
| `2019-02-21` | `S2A_38SMB_20190221_0_L2A` | `chip_213` | `R135` | `5/5` | 978.2 | 694.2 | 0.710 | 2.622 | `21.6 / 41.6 / 86.9 / 125.1` | `29.9 / 17.9 °C` | Inside MoHE 15–21 Feb; wide dark plume |
| `2019-02-23` | `S2B_38SMB_20190223_0_L2A` | `chip_048` | `R092` | `5/5` | 1086.0 | 760.5 | 0.700 | 2.712 | `2.9 / 41.7 / 87.0 / 125.0` | `29.9 / 19.9 °C` | Wide dark plume persisting post-rain |
| `2019-04-04` | `S2B_38SMB_20190404_0_L2A` | `chip_106` | `R092` | `5/5` | 923.0 | 719.0 | 0.779 | 1.962 | `39.1 / 70.0 / 124.8 / 176.7` | `33.9 / 26.7 °C` | Peak spring rain; Hamrin +330M m³ on 5 Apr |
| `2026-04-05` *(ref)* | `S2C_38SMB_20260405_0_L2A` | `chip_159` | `R135` | `5/5` | 2192.2 | 1349.0 | 0.615 | 3.520 | `5.0 / 161.4 / 207.6 / 226.0` | `76.5 / 23.8 °C` | April 2026 event reference |
| `2026-04-07` *(ref)* | `S2B_38SMB_20260407_1_L2A` | `chip_123` | `R092` | `5/5` | 1396.0 | 912.0 | 0.653 | 3.159 | `2.6 / 126.7 / 207.0 / 224.8` | `64.9 / 26.5 °C` | April 2026 event reference |

### Key Hamrin Rainfall Waves Before the 2019 `wide` Scenes
- **Nov–Dec 2018 (pre-conditioning):** `115.6 mm` over 17 days peaking `2018-12-08`, `199.6 mm` over 60 days by `2018-12-28` (triggered B1 in Dec 2018).
- **Late Jan – mid Feb 2019:** `2019-01-27` (`17.6 mm`), `2019-01-28` (`26.2 mm`), `2019-02-08` (`10.4 mm`), `2019-02-15` (`17.9 mm`). B1 (`17d >= 100 mm`) did not fire because rainfall was spread across consecutive waves (`17d` peaked at `62.7 mm`, while `60d` stayed `105–171 mm`).
- **Mid Mar – early Apr 2019:** `2019-03-14` (`23.3 mm`), `2019-03-17` (`20.1 mm`), `2019-03-24/25` (`21.5 mm`), `2019-03-31` (`22.8 mm`), `2019-04-01` (`9.8 mm`), `2019-04-02` (`5.5 mm`) -> `17d` peaked at `89.7 mm` (`10.3 mm` below B1's provisional `100 mm` threshold) and `30d` reached `124.8 mm`.

---

## 3. External Reports & Links (Regional/Weekly Context — Not Per-Scene Verification)

### Winter–Spring 2019 (Regional Pollution, Sewage Flush, & Diyala/Hamrin Flood Reports)
1. **Human Rights Watch — *Basra is Thirsty: Iraq's Failure to Manage the Water Crisis* (22 July 2019):**
   - English: https://www.hrw.org/report/2019/07/22/basra-thirsty/iraqs-failure-manage-water-crisis
   - Arabic: https://www.hrw.org/ar/report/2019/07/22/331987
   - *Report summary (Section III, footnotes 149–152):* Cites the Iraqi Ministry of Health and Environment's **Second Weekly Water Quality Report (8–14 February 2019)** and **Third Weekly Water Quality Report (15–21 February 2019)**: recorded a sharp rise in organic pollutants, fecal coliform, and pathogenic bacteria in the Tigris linked by the report to **rain and flooding sweeping accumulated contaminants from the Al-Rustamiyah sewage treatment plant into the Tigris**, with significant sewage levels in the **Diyala and Tigris rivers near Baghdad, Wasit, Maysan, and Basra**. Also cites the Iraqi Prime Minister's Feb 2019 press conference figure of ~5 million m³/day of raw sewage entering the Tigris.
2. **UN OCHA — *Iraq: Humanitarian Bulletin, January/February/March 2019* (26 March 2019):**
   - https://www.unocha.org/publications/report/iraq/iraq-humanitarian-bulletin-januaryfebruarymarch-2019-issued-26-march-2019-enarku
   - *Report summary:* Documents heavy seasonal rainfalls in early February and March 2019 causing Tigris river levels to rise above banks and damage river infrastructure.
3. **Euronews Arabic — Darbandikhan Dam releases on the upper Diyala River (1 March 2019):**
   - https://arabic.euronews.com/2019/03/01/officials-empty-darbandikhan-dam-in-kurdistan-from-water-after-heavy-rains
   - *Report summary:* Authorities released large water volumes from Darbandikhan Dam (upstream of Hamrin on the Diyala River) due to heavy rains.
4. **UN OCHA — *Iraq Floods Update No. 1* (3 April 2019) & *Update No. 2* (10 April 2019):**
   - https://unocha.org/publications/report/iraq/iraq-floods-update-no-1-3-april-2019
   - https://www.unocha.org/publications/report/iraq/iraq-floods-update-no-2-10-april-2019
   - *Report summary:* Late March / early April storms impacted Diyala, Wasit, and the Tigris corridor; dams in Diyala governorate operated at or near capacity, with rising water levels causing flooding and evacuations across Diyala, Wasit, and Maysan.
5. **Baghdad Today — Diyala Crisis Cell report on Lake Hamrin storage (5 April 2019):**
   - https://baghdadtoday.news/80232-.html
   - *Report summary:* Reported on 5 April 2019 that Lake Hamrin storage exceeded its design capacity by **330 million m³** (one day after the `2019-04-04` `wide` scene).

### Summer 2018 (Drought, Low Flows, Chronic Sewage — No Specific Jul–Aug Confluence Event Found)
6. **Al Jazeera — *Iraq's farmers hit hard by water shortages* (3 August 2018):**
   - https://www.aljazeera.com/news/2018/8/3/iraqs-farmers-hit-hard-by-water-shortages
   - *Report summary:* Documents severe summer 2018 drought and unusually shallow Tigris river levels near Baghdad following low winter rainfall and upstream dam impoundment (Ilisu Dam filling began 1 July 2018).
7. **UNICEF — *Iraq Monthly Humanitarian Situation Report, July 2018* (31 July 2018):**
   - https://reliefweb.int/report/iraq/unicef-iraq-monthly-humanitarian-situation-report-july-2018
   - *Report summary:* Confirms rapidly declining Tigris/Euphrates water levels and severe rainfall deficit across Iraq in July 2018.
8. **Save the Tigris Campaign — *Tigris River Pollution in Baghdad* (released Feb / posted 5 April 2018) & Applied Water Science (24 May 2018):**
   - https://savethetigris.org/new-report-addresses-pollution-of-the-tigris-river-in-baghdad
   - https://link.springer.com/article/10.1007/s13201-018-0707-9
   - *Report summary:* Documents chronic municipal/industrial sewage discharge from Al-Rustamiyah WWTP into the Diyala and Tigris rivers in Baghdad (background condition, not a specific Jul–Aug 2018 acute spike).
9. **WHO EMRO (20 November 2018) & Al-Sabah (9 November 2018) — Late-2018 Fish Kill Timing Check:**
   - https://www.emro.who.int/ar/press-releases/2018-arabic/whoandministryofhealthinvestigatethemassivedeathoffishiniraq.html
   - https://alsabaah.iq/1189-.html
   - *Report summary:* Confirms the major 2018 Iraqi mass fish kill occurred in **late October–November 2018** (primarily Euphrates/Babil/Al-Hindiyah, plus Kut and north of Baghdad) — **not** during our July–August 2018 `wide` dates.

---

## 4. Implications for PR5 (T2.2, T2.3, T2.4)

- **T2.2 (Water polygon & SCL screening):** Partial clouds appear near the confluence on `2019-02-18` (and other scenes in the archive), confirming the need for pixel-level SCL screening plus a clean river-channel water mask.
- **T2.3 (Glint correction):** `2018-08-05` and `2018-08-10` (`R135`) vividly demonstrate **directional sunglint on the east–west upstream Tigris reach** inflating `dn/up` darkness alerts during zero-rain summer drought, while `2026-04-05` (`up_br=2192.2`) is turbid flood water that passed B0's `2200` brightness cap by only `7.8` units.
- **T2.4 (Plume width F4):** Must distinguish wide full-channel plumes (Feb/Apr 2019 and Apr 2026) from narrow east-bank ribbons and summer glint-induced upstream brightness bias.
