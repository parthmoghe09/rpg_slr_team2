# Feature engineering

All engineered features are row-wise formulas on pre-test fields: no statistic is learned from data, so they cannot leak across folds. Each has a stated physical meaning; features without one were not created.

| feature | formula | physical rationale | spearman with target (dev) | final model mean |SHAP| (h) |
|---|---|---|---|---|
| FE Section Ratio (H/W) | Sec. Height / Width | Measured aspect ratio of the inflated section; taller sections flex more per load. | 0.058 | 0.304 |
| FE Aspect Deviation | 100 x Sec. Height / Width - Aspect Ratio | How far the built tyre departs from its nominal aspect ratio (radial sizes only; blank for bias sizes, which have no nominal ratio). | 0.088 | 0.430 |
| FE Width / Nominal | Width / Nominal Section Width | Inflated growth of the section relative to its designation. | -0.039 | 0.264 |
| FE Rim Width Ratio | Rim Width x 25.4 / Width | Rim-to-section fit; a narrow rim pinches the bead area. | -0.024 | 0.395 |
| FE Weight per Envelope | Tyre Weight D&D Spec / (OD x Width x Sec. Height) [kg per m3] | Material density of the build; more rubber and cord per envelope volume. | -0.036 | 0.684 |
| FE Load per Pressure | Load 100% / Pressure [kgf per psi] | Rated load carried per unit inflation; a proxy for the footprint the air pressure must support. | -0.133 | 0.344 |
| FE Load per Weight | Load 100% / Tyre Weight D&D Spec | Rated load relative to the amount of material carrying it. | -0.041 | 0.947 |
| FE Load per Envelope | Load 100% / (Width x OD) [kgf per m2] | Rated load relative to the tyre's side-view footprint dimensions. | -0.166 | 2.225 |
| FE Carcass Strength Index | Qty of Plies x mean(IP EPI x IP denier, OP EPI x OP denier) / 1000 | Total cord strength in the carcass (ends per inch x linear density x plies). | -0.029 | 0.047 |
| FE Carcass Strength per Load | Carcass Strength Index / Load 100% x 1000 | Reinforcement reserve per kgf of rated load. | 0.260 | 0.755 |
| FE Breaker Reinforcement | Qty of Breakers x Breaker EPI (Spec) | Crown reinforcement density. | -0.172 | 0.701 |
| FE Bead Wires | Bead Wire Strands x Bead Wire Turns | Number of bead wire ends anchoring the carcass. | -0.114 | 0.189 |
| FE Bead Wires per Load | Bead Wires / Load 100% x 1000 | Bead anchoring per kgf of rated load. | 0.201 | 1.105 |
| FE Shoulder/Centre Gauge | Total Shoulder / Total Centre | Shoulder rubber thickness relative to the crown; shoulders run hottest. | 0.060 | 0.274 |
| FE Undertread Fraction | Under Tread Centre UT / Total Centre | Share of crown gauge that is undertread (heat build-up layer). | 0.075 | 0.255 |
| FE Turn-up Ratio | Turn-up Height Ply1 / Sec. Height | Height of the main ply turn-up relative to the section (sidewall reinforcement reach). | -0.112 | 0.280 |
| FE Plies from Construction | sum of the numbers in the turn-up and turn-down codes (e.g. 3U+3U, 1D -> 7) | Ply count implied by the construction code; cross-checks Qty of Plies. | 0.024 | 0.081 |

Effect (iteration 3, ExtraTrees, 15 group-CV splits): MAE 21.94 h with base features vs 21.86 h with engineered features added; LightGBM 23.04 vs 22.84 h. The gain is small and within one fold-standard-deviation. Engineered features were kept because they are cheap, physically interpretable and several (load per envelope, load per weight, bead wires per load) rank among the top SHAP features.
