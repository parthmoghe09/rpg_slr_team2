"""Step 2: exploratory data analysis and Pearson/Spearman correlation mapping, on the DEVELOPMENT rows only
(the hold-out Sizes are not looked at). Outputs: outputs/02_eda/ (figures, correlation matrices, eda_report.md)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import seaborn as sns
from matplotlib.colors import LinearSegmentedColormap
from scipy import stats

import config as K
import features as F
from report import BLUE, GRID, INK, MUTED, ORANGE, Md, dump, plt, save

OUT = K.OUT / "02_eda"
FIG = OUT / "figures"
DIVERGING = LinearSegmentedColormap.from_list("blue_gray_orange", [BLUE, "#f0efec", ORANGE])


def load_dev():
    df = pd.read_csv(K.CLEAN_DIR / "endurance_clean.csv", low_memory=False)
    return df[df.partition == "development"].reset_index(drop=True)


def vif(frame: pd.DataFrame) -> pd.Series:
    """VIF_j = j-th diagonal of the inverse correlation matrix (median-imputed, standardised numerics)."""
    x = frame.fillna(frame.median())
    x = x.loc[:, x.std() > 0]
    c = np.corrcoef(((x - x.mean()) / x.std()).to_numpy(), rowvar=False)
    return pd.Series(np.diag(np.linalg.pinv(c)), index=x.columns).sort_values(ascending=False)


def main():
    FIG.mkdir(parents=True, exist_ok=True)
    d = load_dev()
    y = d[K.TARGET]
    num, cat = F.feature_lists(engineered=True)
    base_num = [c for c in num if not c.startswith("FE ")]
    md = Md("Exploratory data analysis (development set)")
    md.p(f"{len(d)} tests, {d[K.GROUP].nunique()} Sizes. Hold-out rows are excluded from every figure and statistic "
         "here. Tests within a Size are not independent, so p-values below are descriptive, not confirmatory. "
         "Correlation is association, not causation.")

    # ------------------------------------------------------------------------------ target
    fig, ax = plt.subplots(1, 3, figsize=(15, 4))
    ax[0].hist(y, bins=60, color=BLUE, edgecolor="white", linewidth=0.6)
    modes = y.round(2).value_counts().head(5)
    for v in modes.index:
        ax[0].axvline(v, color=ORANGE, linewidth=1, alpha=0.8)
    lab = [f"{v:g} h (n={n})" for v, n in modes.items()]
    ax[0].set(title="Total Duration; orange = most frequent values\n" + ", ".join(lab[:3]) + ",\n" + ", ".join(lab[3:]),
              xlabel="hours", ylabel="tests")
    ax[1].hist(np.log(y), bins=50, color=BLUE, edgecolor="white", linewidth=0.6)
    ax[1].set(title="log(Total Duration)\n", xlabel="log hours")
    stats.probplot(y, dist="norm", plot=ax[2])
    ax[2].get_lines()[0].set(color=BLUE, markersize=3)
    ax[2].get_lines()[1].set(color=ORANGE)
    ax[2].set(title="Normal Q-Q\n")
    save(fig, FIG / "01_target_distribution.png")
    tgt = {"n": int(len(y)), "mean": y.mean(), "median": y.median(), "std": y.std(), "skewness": float(y.skew()),
           "excess_kurtosis": float(y.kurt()), "share_at_5_most_common_values": float(y.round(2).value_counts().head(5).sum() / len(y)),
           "below_10h": int((y < K.NEAR_ZERO_HOURS).sum())}
    md.h("Target distribution").img("figures/01_target_distribution.png")
    md.t(pd.DataFrame([tgt]).round(3))
    md.p(f"{tgt['share_at_5_most_common_values']:.0%} of development tests end exactly at one of five values "
         "(95, 150, 87, 47, 75 h): planned schedule lengths. The target is a mixture of censored schedule ends and "
         "failure times; this, not noise in the predictors, is its dominant structure.")

    # ------------------------------------------------------------------------------ numeric distributions
    groups = {g: [c for c in cols if c in base_num] for g, cols in K.FEATURE_GROUPS.items()}
    groups["engineered"] = [c for c in num if c.startswith("FE ")]
    for gi, (g, cols) in enumerate(groups.items()):
        if not cols:
            continue
        n = len(cols)
        r = int(np.ceil(n / 6))
        fig, axes = plt.subplots(r, 6, figsize=(18, 2.4 * r))
        for a, c in zip(np.ravel(axes), cols):
            a.hist(d[c].dropna(), bins=30, color=BLUE, edgecolor="white", linewidth=0.4)
            a.set_title(c[:38], fontsize=7)
            a.tick_params(labelsize=6)
        for a in np.ravel(axes)[n:]:
            a.axis("off")
        save(fig, FIG / f"02_numeric_distributions_{gi}_{g.replace(' ', '_')}.png")
        md.h(f"Numeric distributions: {g}", 3).img(f"figures/02_numeric_distributions_{gi}_{g.replace(' ', '_')}.png")
    sk = d[num].skew().sort_values(key=np.abs, ascending=False).head(10)
    md.p("Most skewed numeric features: " + ", ".join(f"{k} ({v:.1f})" for k, v in sk.items()) + ".")

    # ------------------------------------------------------------------------------ categorical frequencies
    fig, axes = plt.subplots(3, 5, figsize=(18, 9))
    for a, c in zip(np.ravel(axes), cat):
        vc = d[c].fillna("(blank)").value_counts().head(10)[::-1]
        a.barh(vc.index.astype(str), vc.values, color=BLUE, height=0.7)
        a.set_title(c, fontsize=8)
        a.tick_params(labelsize=6)
        a.grid(False, axis="y")
    for a in np.ravel(axes)[len(cat):]:
        a.axis("off")
    save(fig, FIG / "03_categorical_frequencies.png")
    md.h("Categorical frequencies").img("figures/03_categorical_frequencies.png")

    # ------------------------------------------------------------------------------ missingness
    miss = d.sort_values(K.GROUP)[K.BASE_FEATURES].isna()
    miss = miss.loc[:, miss.any()]
    fig, ax = plt.subplots(figsize=(16, 7))
    ax.imshow(miss.to_numpy().T, aspect="auto", cmap=LinearSegmentedColormap.from_list("m", ["#f6f5f2", BLUE]),
              interpolation="nearest")
    ax.set_yticks(range(miss.shape[1]), [c[:40] for c in miss.columns], fontsize=6)
    ax.set_xlabel("tests (sorted by Size)")
    ax.set_title("Missing values (blue = blank) in eligible features")
    ax.grid(False)
    save(fig, FIG / "04_missing_heatmap.png")
    co = d[[c for c in K.BASE_FEATURES if d[c].isna().mean() > 0.05]].isna().astype(int).corr()
    md.h("Missing-value patterns").img("figures/04_missing_heatmap.png")
    md.p("Blanks come in blocks (by Size and construction): e.g. VF/IF, CHO/CFO/NRO and Ply Rating are filled only for "
         "some product lines, Turn-up Ply2/Ply3 only for multi-turn-up constructions. Strongest co-missing pairs: "
         + ", ".join(f"{a} & {b} ({v:.2f})" for (a, b), v in co.where(np.triu(np.ones(co.shape, bool), 1)).stack()
                     .sort_values(ascending=False).head(5).items()) + ".")

    # ------------------------------------------------------------------------------ correlations
    cols = num + [K.TARGET]
    pear = d[cols].corr(method="pearson", min_periods=30)
    spear = d[cols].corr(method="spearman", min_periods=30)
    pear.to_csv(OUT / "pearson_matrix.csv")
    spear.to_csv(OUT / "spearman_matrix.csv")
    for name, mat in (("pearson", pear), ("spearman", spear)):
        order = mat[K.TARGET].abs().sort_values(ascending=False).index
        fig, ax = plt.subplots(figsize=(18, 16))
        im = ax.imshow(mat.loc[order, order], cmap=DIVERGING, vmin=-1, vmax=1)
        ax.set_xticks(range(len(order)), [c[:28] for c in order], rotation=90, fontsize=5)
        ax.set_yticks(range(len(order)), [c[:28] for c in order], fontsize=5)
        ax.grid(False)
        ax.set_title(f"{name.capitalize()} correlation (ordered by |correlation| with Total Duration, first row/column)")
        fig.colorbar(im, ax=ax, shrink=0.6)
        save(fig, FIG / f"05_correlation_heatmap_{name}.png")
    tc = pd.DataFrame({"pearson": pear[K.TARGET].drop(K.TARGET), "spearman": spear[K.TARGET].drop(K.TARGET)})
    pvals = {c: stats.spearmanr(d[c], y, nan_policy="omit").pvalue for c in num}
    tc["spearman_p"] = pd.Series(pvals)
    tc["n"] = d[num].notna().sum()
    tc = tc.reindex(tc.spearman.abs().sort_values(ascending=False).index)
    tc.to_csv(OUT / "target_correlations.csv")
    top = tc.head(25)[::-1]
    fig, ax = plt.subplots(figsize=(9, 8))
    yy = np.arange(len(top))
    ax.barh(yy - 0.2, top.pearson, height=0.38, color=BLUE, label="Pearson")
    ax.barh(yy + 0.2, top.spearman, height=0.38, color=ORANGE, label="Spearman")
    ax.set_yticks(yy, [c[:42] for c in top.index], fontsize=7)
    ax.axvline(0, color=MUTED, linewidth=0.8)
    ax.set(title="Correlation with Total Duration (top 25 by |Spearman|)", xlabel="correlation")
    ax.legend(frameon=False)
    ax.grid(False, axis="y")
    save(fig, FIG / "06_target_correlations.png")
    md.h("Correlation with the target").img("figures/06_target_correlations.png")
    md.img("figures/05_correlation_heatmap_pearson.png").img("figures/05_correlation_heatmap_spearman.png")
    md.t(tc.head(20).round(3), index=True)
    strongest = float(tc.spearman.abs().max())
    meaningful = tc[(tc.spearman.abs() >= 0.2) & (tc.spearman_p < 0.01)]
    md.p(f"The strongest monotonic association of any pre-test feature with Total Duration is |rho| = {strongest:.2f}. "
         f"{len(meaningful)} features reach |rho| >= 0.2 (descriptive p < 0.01): "
         + (", ".join(meaningful.index[:15]) if len(meaningful) else "none") + ". No single feature explains more than "
         f"{strongest ** 2:.0%} of the rank variance.")

    # ------------------------------------------------------------------------------ feature vs target
    t12 = list(tc.index[:12])
    fig, axes = plt.subplots(3, 4, figsize=(16, 10))
    for a, c in zip(np.ravel(axes), t12):
        a.scatter(d[c], y, s=10, color=BLUE, alpha=0.5, edgecolors="none")
        a.set_title(f"{c[:40]}\nrho={tc.at[c, 'spearman']:.2f}", fontsize=8)
        a.set_ylabel("hours", fontsize=7)
        a.tick_params(labelsize=6)
    save(fig, FIG / "07_feature_vs_target.png")
    md.h("Feature versus target (top 12 by |Spearman|)").img("figures/07_feature_vs_target.png")
    md.p("Every panel shows the same horizontal bands at 95, 150 and 87 h across the whole range of the feature: the "
         "schedule end points do not move with tyre design.")

    t5 = list(tc.index[:5])
    g = sns.pairplot(d[t5 + [K.TARGET]].rename(columns=lambda c: c[:22]), corner=True,
                     plot_kws={"s": 8, "color": BLUE, "alpha": 0.5, "edgecolor": "none"},
                     diag_kws={"color": BLUE, "edgecolor": "white"})
    g.figure.suptitle("Pairwise relationships: five highest-|Spearman| features and the target", y=1.01, color=INK)
    g.savefig(FIG / "08_pairplot_top5.png", dpi=110)
    plt.close(g.figure)
    md.h("Pairwise relationships").img("figures/08_pairplot_top5.png")

    # ------------------------------------------------------------------------------ target by categories
    cats_show = ["Tyre Type", "Construction Turn-up (U)", "Construction Turn-down (D)", "Construction Breaker / Belt (B)",
                 "Belt Type", "Breaker Cord Type", "Breaker Cord Family", "TL/TT", "Rim Code", "Tread Compound Code",
                 "SS 1", "Size Format"]
    fig, axes = plt.subplots(3, 4, figsize=(18, 11))
    kw = []
    for a, c in zip(np.ravel(axes), cats_show):
        lv = d[c].fillna("(blank)").value_counts()
        lv = lv[lv >= 5].index[:10]
        data = [y[d[c].fillna("(blank)") == v] for v in lv]
        a.boxplot(data, vert=False, patch_artist=True, widths=0.6,
                  boxprops=dict(facecolor="#dbe7f7", edgecolor=BLUE), medianprops=dict(color=ORANGE, linewidth=1.5),
                  whiskerprops=dict(color=MUTED), capprops=dict(color=MUTED), flierprops=dict(markersize=2, markeredgecolor=MUTED))
        a.set_yticks(range(1, len(lv) + 1), [str(v)[:18] for v in lv], fontsize=7)
        a.set_title(c, fontsize=8)
        a.set_xlabel("hours", fontsize=7)
        if len(data) > 1:
            h = stats.kruskal(*data)
            n = sum(len(x) for x in data)
            kw.append({"category": c, "levels (n>=5)": len(data), "Kruskal-Wallis H": h.statistic, "p (descriptive)": h.pvalue,
                       "epsilon-squared": (h.statistic - len(data) + 1) / (n - len(data))})
    save(fig, FIG / "09_target_by_category.png")
    md.h("Target across tyre types and construction categories").img("figures/09_target_by_category.png")
    md.t(pd.DataFrame(kw).sort_values("epsilon-squared", ascending=False).round(4))

    sizes = d[K.GROUP].value_counts()
    sizes = sizes[sizes >= 4].index[:25]
    fig, ax = plt.subplots(1, 2, figsize=(17, 7), gridspec_kw={"width_ratios": [1.4, 1]})
    ax[0].boxplot([y[d[K.GROUP] == s] for s in sizes], vert=False, patch_artist=True,
                  boxprops=dict(facecolor="#dbe7f7", edgecolor=BLUE), medianprops=dict(color=ORANGE, linewidth=1.5))
    ax[0].set_yticks(range(1, len(sizes) + 1), sizes, fontsize=7)
    ax[0].set(title="Total Duration by Size (Sizes with >= 4 tests)", xlabel="hours")
    ax[1].scatter(d["LI 1"], y, s=10, color=BLUE, alpha=0.5, edgecolors="none")
    ax[1].set(title=f"Total Duration vs load index (LI 1), rho={stats.spearmanr(d['LI 1'], y, nan_policy='omit').statistic:.2f}",
              xlabel="LI 1", ylabel="hours")
    save(fig, FIG / "10_target_by_size_and_load_index.png")
    within = d.groupby(K.GROUP)[K.TARGET].agg(["size", "std"]).query("size >= 2")
    md.h("Target across sizes and load indices").img("figures/10_target_by_size_and_load_index.png")
    md.p(f"Within-Size spread is large: across the {len(within)} Sizes with 2+ tests, the median within-Size standard "
         f"deviation is {within['std'].median():.1f} h (overall SD {y.std():.1f} h). The same size tested twice often "
         "ends at different schedule points (e.g. 87 h vs 150 h).")

    # ------------------------------------------------------------------------------ outliers
    q1, q3 = y.quantile([0.25, 0.75])
    iqr = q3 - q1
    out = d[(y < q1 - 1.5 * iqr) | (y > q3 + 1.5 * iqr)]
    fig, ax = plt.subplots(figsize=(10, 2.8))
    ax.boxplot(y, vert=False, widths=0.5, patch_artist=True, boxprops=dict(facecolor="#dbe7f7", edgecolor=BLUE),
               medianprops=dict(color=ORANGE, linewidth=1.5), flierprops=dict(markersize=4, markeredgecolor=ORANGE))
    ax.set(title=f"Total Duration outliers (1.5 IQR rule): {len(out)} tests", xlabel="hours")
    ax.set_yticks([])
    save(fig, FIG / "11_target_outliers.png")
    md.h("Outlier analysis").img("figures/11_target_outliers.png")
    md.p(f"{len(out)} development tests fall outside 1.5 IQR ([{q1 - 1.5 * iqr:.1f}, {q3 + 1.5 * iqr:.1f}] h): "
         f"{int((out[K.TARGET] > q3).sum())} long (mostly the 150 h schedule) and {int((out[K.TARGET] < q1).sum())} short "
         "(early failures or short high-load protocols). They are real test outcomes and are kept; models are compared "
         "on MAE and MedAE as well as RMSE so a few extremes cannot decide the ranking.")

    # ------------------------------------------------------------------------------ multicollinearity
    v = vif(d[num])
    v.rename("VIF").to_csv(OUT / "vif.csv")
    sp = spear.loc[num, num]
    pairs = sp.where(np.triu(np.ones(sp.shape, bool), 1)).stack()
    hi = pairs[pairs.abs() > 0.9].sort_values(key=np.abs, ascending=False)
    hi.rename("spearman").to_csv(OUT / "high_correlation_pairs.csv")
    md.h("Multicollinearity")
    md.p(f"{int((v > 10).sum())} of {len(v)} numeric features have VIF > 10 and {int((v > 100).sum())} exceed 100; "
         f"{len(hi)} feature pairs have |Spearman| > 0.9. Largest VIFs:")
    md.t(v.head(15).rename("VIF").to_frame().round(1), index=True)
    md.p("Most redundant pairs (|Spearman| > 0.9):")
    md.t(hi.head(25).rename("spearman").reset_index().rename(columns={"level_0": "feature A", "level_1": "feature B"}).round(3))
    md.p("Redundant groups are physically expected: OD / Initial Circumference (= pi x OD), spec weight D&D / Plant, "
         "OD / rim diameter / section height, Load 100% / load index, the IP/OP ply pairs. Highly correlated features are "
         "not removed by default (they can carry different information, e.g. measured vs specified weight); the "
         "multicollinearity-reduced feature set is evaluated as one option in step 3, with the filter fitted inside "
         "each training fold.")
    dump({"target": tgt, "strongest_abs_spearman": strongest, "n_features_abs_rho_ge_0.2": int(len(meaningful)),
          "vif_gt_10": int((v > 10).sum()), "pairs_abs_rho_gt_0.9": int(len(hi))}, OUT / "eda_summary.json")
    md.write(OUT / "eda_report.md")
    print(f"EDA done: strongest |rho| = {strongest:.3f}; {len(meaningful)} features with |rho|>=0.2; VIF>10: {(v > 10).sum()}")


if __name__ == "__main__":
    main()
