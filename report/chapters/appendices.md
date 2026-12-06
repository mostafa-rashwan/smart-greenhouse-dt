# References

IEEE style. Every entry is still **UNVERIFIED** (see `report/references_candidates.md`); verify before
submission and renumber if any entry is dropped.

[1] C. Pylianidis, S. Osinga, and I. N. Athanasiadis, "Introducing digital twins to agriculture," *Comput.
Electron. Agric.*, vol. 184, Art. no. 105942, 2021, doi: 10.1016/j.compag.2020.105942.

[2] C. Verdouw, B. Tekinerdogan, A. Beulens, and S. Wolfert, "Digital twins in smart farming," *Agric. Syst.*,
vol. 189, Art. no. 103046, 2021, doi: 10.1016/j.agsy.2020.103046.

[3] L. Ariesen-Verschuur, C. Verdouw, and B. Tekinerdogan, "Digital twins in greenhouse horticulture: A
review," *Comput. Electron. Agric.*, 2022, doi: 10.1016/j.compag.2022.107183.

[4] A. C. Tagarakis *et al.*, "Digital twins in agriculture and forestry: A review," *Sensors*, vol. 24, no. 10,
Art. no. 3117, 2024, doi: 10.3390/s24103117.

[5] "Enhancing smart agriculture by implementing digital twins: A comprehensive review," *Sensors*, vol. 23,
no. 16, Art. no. 7128, 2023, doi: 10.3390/s23167128. [authors to complete]

[6] J. Escribà-Gelonch *et al.*, [title to verify: review of digital twins in precision agriculture], *J. Agric.
Food Chem.*, 2024, doi: 10.1021/acs.jafc.4c01934.

[7] D. A. Howard *et al.*, [title to verify: greenhouse digital twin framework], Springer conference chapter,
2020, doi: 10.1007/978-3-030-58356-9_34.

[8] "Setting up a digital twin assisted greenhouse architecture," *Amer. J. Eng. Appl. Sci.*, vol. 15, pp.
230–238, 2022, doi: 10.3844/ajeassp.2022.230.238. [authors to complete]

[9] "Modelling the temperature inside a greenhouse tunnel," *AgriEngineering*, vol. 6, no. 1, 2024,
doi: 10.3390/agriengineering6010017. [authors to complete]

[10] D. Katzin, S. van Mourik, F. Kempkes, and E. J. van Henten, "GreenLight – An open source model for
greenhouses with supplemental lighting: Evaluation of heat requirements under LED and HPS lamps," *Biosyst.
Eng.*, vol. 194, pp. 61–81, 2020, doi: 10.1016/j.biosystemseng.2020.03.010.

[11] F. Bersani, A. Ouammi, R. Sacile, and E. Zero, "Model predictive control of smart greenhouses as the path
towards near zero energy consumption," *Energies*, vol. 13, no. 14, Art. no. 3647, 2020,
doi: 10.3390/en13143647.

[12] S. Kerkhof and T. Keviczky, "Predictive control of autonomous greenhouses: A data-driven approach," in
*Proc. Eur. Control Conf. (ECC)*, 2021, doi: 10.23919/ECC54610.2021.9655228.

[13] D. Lin, L. Zhang, and X. Xia, "Model predictive control of a Venlo-type greenhouse system considering
electrical energy, water and carbon dioxide consumption," *Appl. Energy*, vol. 298, Art. no. 117163, 2021,
doi: 10.1016/j.apenergy.2021.117163.

[14] F. Tao, H. Zhang, A. Liu, and A. Y. C. Nee, "Digital twin in industry: State-of-the-art," *IEEE Trans. Ind.
Informat.*, vol. 15, no. 4, pp. 2405–2415, 2019, doi: 10.1109/TII.2018.2873186.

[15] A. Fuller, Z. Fan, C. Day, and C. Barlow, "Digital twin: Enabling technologies, challenges and open
research," *IEEE Access*, vol. 8, pp. 108952–108971, 2020, doi: 10.1109/ACCESS.2020.2998358.

[16] D. Jones, C. Snider, A. Nassehi, J. Yon, and B. Hicks, "Characterising the digital twin: A systematic
literature review," *CIRP J. Manuf. Sci. Technol.*, vol. 29, pp. 36–52, 2020, doi: 10.1016/j.cirpj.2020.02.002.

[17] M. S. Farooq, S. Riaz, A. Abid, K. Abid, and M. A. Naeem, "A survey on the role of IoT in agriculture for the
implementation of smart farming," *IEEE Access*, vol. 7, pp. 156237–156271, 2019,
doi: 10.1109/ACCESS.2019.2949703.

[18] "Monitoring of environmental variables in greenhouse crops through an IoT wireless sensor network,"
*DYNA*, vol. 92, no. 235, 2025, doi: 10.15446/dyna.v92n235.115402. [authors to complete]

[19] R. A. Light, "Mosquitto: Server and client implementation of the MQTT protocol," *J. Open Source Softw.*,
vol. 2, no. 13, Art. no. 265, 2017, doi: 10.21105/joss.00265.

[20] "A predictive greenhouse digital twin for controlled environment agriculture," SCITEPRESS, 2025,
doi: 10.5220/0013479900003929. [authors to complete]

# Appendices

## A. Repository and how to run

Repository: <https://github.com/mostafa-rashwan/smart-greenhouse-dt>. Quick start: `cp .env.example .env`
(set a unique `TEAM_ID`), `make setup`, `make up`, `make demo`, then open Node-RED at
<http://localhost:1880/dashboard> and Grafana at <http://localhost:3000>. See `README.md` and `docs/RUNBOOK.md`.

## B. Datasheets used

DHT22/AM2302 (Aosong), BH1750FVI (ROHM), ESP32 (Espressif, datasheet v4), SRD-05VDC relay (Songle), IRLZ44N
(Infineon), LM2596 (TI), SSD1306 (Solomon Systech). Values used: `report/tables/power_budget.md`.

## C. Test logs

Verification outputs of every task are pasted in `docs/NOTES.md` (sections T00 to T15), including the twice-run
end-to-end integration test (T10), the calibration metrics (T06, T11) and the experiment run (T11).

## D. Generated tables

`report/tables/`: `calib_params.md`, `calib_metrics.md`, `param_recovery.md`, `exp_kpis.md`, `exp_whatif.md`,
`exp_e6.md`, `latency.md`, `wiring.md`, `bom.md`, `power_budget.md`, `topics.md`.

## E. Demo video

[[TODO: video link after recording (script in report/video_script.md)]]

## F. Contribution table

[[TODO: team members, student IDs, and who did what (requirements, review, testing, report sections, video)]]
