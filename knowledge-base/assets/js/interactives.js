/* ==========================================================================
   Interactive Labs for KB 1 - KB 5
   Replicates exact Python algorithms from engine/*.py for hands-on learning
   ========================================================================== */

(function () {
  "use strict";

  /* Exact mirror of engine/cf_engine.py */
  function cfAnd(vals) {
    if (!vals.length) return 0.0;
    const res = Math.min(...vals);
    return res === 0 ? 0.0 : res;
  }

  function cfOr(vals) {
    if (!vals.length) return 0.0;
    const res = Math.max(...vals);
    return res === 0 ? 0.0 : res;
  }

  function cfNot(val) {
    return val === 0 ? 0.0 : -val;
  }

  function propagateCf(premise, ruleCf) {
    if (premise <= 0) return 0.0;
    const res = Math.round(premise * ruleCf * 10000) / 10000;
    return res === 0 ? 0.0 : res;
  }

  function combineCf(cf1, cf2) {
    let raw;
    if (cf1 > 0 && cf2 > 0) {
      raw = cf1 + cf2 - cf1 * cf2;
    } else if (cf1 < 0 && cf2 < 0) {
      raw = cf1 + cf2 + cf1 * cf2;
    } else {
      const denom = 1 - Math.min(Math.abs(cf1), Math.abs(cf2));
      if (denom === 0) return 0.0;
      raw = (cf1 + cf2) / denom;
    }
    const rounded = Math.round(raw * 10000) / 10000;
    return rounded === 0 ? 0.0 : rounded;
  }

  function isConverged(oldCf, newCf, iteration, maxIter = 3, eps = 0.01) {
    return Math.abs(newCf - oldCf) < eps || iteration >= maxIter;
  }

  /* ------------------------------------------------------------------------
     KB 1 LAB: OAV Rule & Vehicle Frame Explorer
     ------------------------------------------------------------------------ */
  function initKB1Lab() {
    const root = document.getElementById("lab-kb1");
    if (!root) return;

    const sampleRules = [
      {
        rule_id: "R2_01",
        vehicle_type: ["xe_tay_ga"],
        priority: 2,
        hard_rule: false,
        if_all: ["truyen_dong.tang_toc=rung_dau", "dong_co.tieng_dong=re_phan_noi"],
        if_any: [],
        then: "nguyen_nhan.noi_truoc=mon_bi_noi_hoac_day_curoa",
        cf_rule: 0.85,
        urgency: "trung_binh",
        tier: "Direct (1-tier)",
      },
      {
        rule_id: "R2_02",
        vehicle_type: ["xe_so", "xe_tay_ga"],
        priority: 2,
        hard_rule: false,
        if_all: ["nhien_lieu.tieu_hao=hao_xang", "dong_co.khoi_po=khoi_den"],
        if_any: [],
        then: "ket_luan_trung_gian.nhien_lieu=hoa_khi_qua_giau_xang",
        cf_rule: 0.85,
        urgency: "trung_binh",
        tier: "Tier 1 (Intermediate)",
      },
      {
        rule_id: "R2_07",
        vehicle_type: ["xe_so", "xe_tay_ga"],
        priority: 2,
        hard_rule: false,
        if_all: [
          "ket_luan_trung_gian.nhien_lieu=hoa_khi_qua_giau_xang",
          "nhien_lieu.loc_gio=ban_nghet",
        ],
        if_any: [],
        then: "nguyen_nhan.nhien_lieu=tac_ban_loc_gio_dong_co",
        cf_rule: 0.88,
        urgency: "thap",
        tier: "Tier 2 (Chained)",
      },
      {
        rule_id: "R2_24",
        vehicle_type: ["xe_so"],
        priority: 2,
        hard_rule: false,
        if_all: [],
        if_any: [
          "truyen_dong.con_tay=kho_cat_hoac_dinh_con",
          "truyen_dong.hop_so=vao_so_cung_hoac_nhay_so",
        ],
        then: "nguyen_nhan.hop_so=sai_hanh_trinh_con_tay_hoac_mon_cang_cua_so",
        cf_rule: 0.86,
        urgency: "trung_binh",
        tier: "Direct (OR logic)",
      },
      {
        rule_id: "R2_30",
        vehicle_type: ["xe_so", "xe_tay_ga"],
        priority: 1,
        hard_rule: true,
        if_all: ["an_toan.ro_ri=chay_xang_duoi_gam"],
        if_any: [],
        then: "nguyen_nhan.an_toan=ro_ri_nhien_lieu_nguy_hiem",
        cf_rule: 1.0,
        urgency: "khan_cap",
        tier: "Hard Rule (Safety)",
      },
      {
        rule_id: "R3_03",
        vehicle_type: ["xe_so", "xe_tay_ga"],
        priority: 2,
        hard_rule: false,
        if_all: ["khoi_dong.de_may=khong_no", "dien.den_pha=mo_yeu"],
        if_any: [],
        then: "ket_luan_trung_gian.dien=dien_ap_he_thong_thap",
        cf_rule: 0.8,
        urgency: "trung_binh",
        tier: "Tier 1 (Intermediate)",
      },
      {
        rule_id: "R3_07",
        vehicle_type: ["xe_so", "xe_tay_ga"],
        priority: 3,
        hard_rule: false,
        if_all: [
          "ket_luan_trung_gian.dien=dien_ap_he_thong_thap",
          "khoi_dong.de_may=khong_no",
        ],
        if_any: [],
        then: "nguyen_nhan.dien=ac_quy_yeu_hoac_hong",
        cf_rule: 0.75,
        urgency: "trung_binh",
        tier: "Tier 2 (Chained)",
      },
      {
        rule_id: "R3_16",
        vehicle_type: ["xe_so", "xe_tay_ga"],
        priority: 1,
        hard_rule: true,
        if_all: [],
        if_any: [
          "dien.mui_khet_khoi=co_xuat_hien",
          "dien.cau_chi_chinh=dut_lai_ngay",
        ],
        then: "nguyen_nhan.dien=chap_chay_ngan_mach_day_dien",
        cf_rule: 0.96,
        urgency: "khan_cap",
        tier: "Hard Rule (Safety)",
      },
    ];

    const vSelect = document.getElementById("kb1-vehicle");
    const tSelect = document.getElementById("kb1-tier");
    const out = document.getElementById("kb1-output");

    function render() {
      const vt = vSelect.value;
      const tier = tSelect.value;
      const matched = sampleRules.filter((r) => {
        if (vt !== "all" && !r.vehicle_type.includes(vt)) return false;
        if (tier === "hard" && !r.hard_rule) return false;
        if (tier === "tier1" && !r.then.startsWith("ket_luan_trung_gian.")) return false;
        if (
          tier === "tier2" &&
          ![...r.if_all, ...r.if_any].some((c) =>
            c.startsWith("ket_luan_trung_gian.")
          )
        )
          return false;
        return true;
      });

      if (!matched.length) {
        out.innerHTML =
          window.getKBLang && window.getKBLang() === "vi"
            ? "<p>Không có luật mẫu nào khớp bộ lọc này.</p>"
            : "<p>No matching sample rules for this filter combination.</p>";
        return;
      }

      const isVi = window.getKBLang && window.getKBLang() === "vi";
      out.innerHTML = matched
        .map((r) => {
          const conds = r.if_all.length
            ? `AND: ${r.if_all.join(" , ")}`
            : `OR: ${r.if_any.join(" , ")}`;
          const parts = r.then.split(/[.=]/);
          return `
            <div style="padding:8px 0; border-bottom:1px solid var(--border);">
              <strong>${r.rule_id}</strong> &middot; <code>${r.tier}</code> &middot; ${isVi ? "Dòng xe" : "Vehicles"}: <code>${r.vehicle_type.join(", ")}</code><br/>
              <span style="font-size:0.84rem;color:var(--text-muted)">IF (${conds})</span><br/>
              <span style="font-size:0.84rem;">THEN <code>${r.then}</code> (Object=<code>${parts[0]}</code>, Attr=<code>${parts[1]}</code>, Val=<code>${parts[2]}</code>) &middot; <code>cf_rule=${r.cf_rule}</code>, <code>priority=${r.priority}</code></span>
            </div>
          `;
        })
        .join("");
    }

    vSelect.addEventListener("change", render);
    tSelect.addEventListener("change", render);
    window.addEventListener("kb-lang-changed", render);
    render();
  }

  /* ------------------------------------------------------------------------
     KB 2 LAB: Stanford CF Calculator + Exercise 2 Convergence Stepper
     ------------------------------------------------------------------------ */
  function initKB2Lab() {
    const cf1El = document.getElementById("kb2-cf1");
    const cf2El = document.getElementById("kb2-cf2");
    const premEl = document.getElementById("kb2-prem");
    const ruleEl = document.getElementById("kb2-rule");
    const calcOut = document.getElementById("kb2-calc-out");
    const stepBtn = document.getElementById("kb2-step-btn");
    const resetBtn = document.getElementById("kb2-reset-btn");
    const cycleOut = document.getElementById("kb2-cycle-out");

    if (cf1El && cf2El && premEl && ruleEl && calcOut) {
      function updateCalc() {
        const cf1 = parseFloat(cf1El.value) || 0;
        const cf2 = parseFloat(cf2El.value) || 0;
        const prem = parseFloat(premEl.value) || 0;
        const ruleCf = parseFloat(ruleEl.value) || 0;

        const andVal = cfAnd([cf1, cf2]);
        const orVal = cfOr([cf1, cf2]);
        const combVal = combineCf(cf1, cf2);
        const propVal = propagateCf(prem, ruleCf);

        const isVi = window.getKBLang && window.getKBLang() === "vi";
        let formulaBranch = isVi
          ? "Trái dấu / bằng 0: (cf1 + cf2) / (1 - min(|cf1|, |cf2|))"
          : "Opposite signs / zero: (cf1 + cf2) / (1 - min(|cf1|, |cf2|))";
        if (cf1 > 0 && cf2 > 0)
          formulaBranch = isVi
            ? "Cùng dương: cf1 + cf2 - cf1 * cf2"
            : "Both positive: cf1 + cf2 - cf1 * cf2";
        else if (cf1 < 0 && cf2 < 0)
          formulaBranch = isVi
            ? "Cùng âm: cf1 + cf2 + cf1 * cf2"
            : "Both negative: cf1 + cf2 + cf1 * cf2";

        const suppressedMsg =
          prem <= 0
            ? isVi
              ? "(tiền đề <= 0 -> luật không kích hoạt)"
              : "(premise <= 0 -> rule suppressed)"
            : "";

        calcOut.innerHTML = `<div class="mono-log">cf_and([${cf1}, ${cf2}])          = ${andVal}
cf_or([${cf1}, ${cf2}])           = ${orVal}
cf_not(${cf1})                    = ${cfNot(cf1)}
combine_cf(${cf1}, ${cf2})        = ${combVal}   (${formulaBranch})
propagate_cf(${prem}, ${ruleCf})  = ${propVal}   ${suppressedMsg}</div>`;
      }

      [cf1El, cf2El, premEl, ruleEl].forEach((el) =>
        el.addEventListener("input", updateCalc)
      );
      window.addEventListener("kb-lang-changed", updateCalc);
      updateCalc();
    }

    if (stepBtn && resetBtn && cycleOut) {
      let iter = 0;
      let sn = 0.0;
      let vdk = 0.3;
      const metMoi = 0.6653;
      const logLines = [
        "Initial state (upstream): met_moi = 0.6653, base van_dong_kem = 0.3, suy_nhuoc = 0.0",
      ];

      function renderCycle() {
        cycleOut.innerHTML = `<div class="mono-log">${logLines.join("\n")}</div>`;
      }

      stepBtn.addEventListener("click", () => {
        if (iter >= 3) return;
        iter += 1;
        const newSn = propagateCf(cfAnd([metMoi, vdk]), 0.8);
        const r6 = propagateCf(newSn, 0.5);
        const newVdk = combineCf(0.3, r6);
        const snConv = isConverged(sn, newSn, iter, 3, 0.01);
        const vdkConv = isConverged(vdk, newVdk, iter, 3, 0.01);
        logLines.push(
          `Iter ${iter}: R5 -> suy_nhuoc: ${sn} -> ${newSn} (|d|=${Math.abs(newSn - sn).toFixed(4)}) | ` +
            `R6 -> van_dong_kem: ${vdk} -> ${newVdk} (|d|=${Math.abs(newVdk - vdk).toFixed(4)}) | ` +
            `converged=${snConv && vdkConv}`
        );
        sn = newSn;
        vdk = newVdk;
        renderCycle();
      });

      resetBtn.addEventListener("click", () => {
        iter = 0;
        sn = 0.0;
        vdk = 0.3;
        logLines.length = 1;
        renderCycle();
      });

      renderCycle();
    }
  }

  /* ------------------------------------------------------------------------
     KB 3 LAB: Multi-Pass Forward Chaining & 3-Tier Conflict Resolution Trace
     ------------------------------------------------------------------------ */
  function initKB3Lab() {
    const sel = document.getElementById("kb3-scenario");
    const runBtn = document.getElementById("kb3-run");
    const out = document.getElementById("kb3-output");
    if (!sel || !runBtn || !out) return;

    const rules = [
      { rule_id: "R2_30", vehicle_type: ["xe_so", "xe_tay_ga"], priority: 1, hard_rule: true, if_all: ["an_toan.ro_ri=chay_xang_duoi_gam"], if_any: [], then: "nguyen_nhan.an_toan=ro_ri_nhien_lieu_nguy_hiem", cf_rule: 1.0 },
      { rule_id: "R3_16", vehicle_type: ["xe_so", "xe_tay_ga"], priority: 1, hard_rule: true, if_all: [], if_any: ["dien.mui_khet_khoi=co_xuat_hien", "dien.cau_chi_chinh=dut_lai_ngay"], then: "nguyen_nhan.dien=chap_chay_ngan_mach_day_dien", cf_rule: 0.96 },
      { rule_id: "R2_02", vehicle_type: ["xe_so", "xe_tay_ga"], priority: 2, hard_rule: false, if_all: ["nhien_lieu.tieu_hao=hao_xang", "dong_co.khoi_po=khoi_den"], if_any: [], then: "ket_luan_trung_gian.nhien_lieu=hoa_khi_qua_giau_xang", cf_rule: 0.85 },
      { rule_id: "R2_07", vehicle_type: ["xe_so", "xe_tay_ga"], priority: 2, hard_rule: false, if_all: ["ket_luan_trung_gian.nhien_lieu=hoa_khi_qua_giau_xang", "nhien_lieu.loc_gio=ban_nghet"], if_any: [], then: "nguyen_nhan.nhien_lieu=tac_ban_loc_gio_dong_co", cf_rule: 0.88 },
      { rule_id: "R3_01", vehicle_type: ["xe_so", "xe_tay_ga"], priority: 2, hard_rule: false, if_all: ["khoi_dong.de_may=khong_no", "khoi_dong.tieng_de=quay_yeu", "dien.den_pha=mo_yeu"], if_any: [], then: "nguyen_nhan.dien=ac_quy_yeu_hoac_hong", cf_rule: 0.85 },
      { rule_id: "R3_18", vehicle_type: ["xe_so", "xe_tay_ga"], priority: 2, hard_rule: false, if_all: ["khoi_dong.de_may=khong_no", "khoi_dong.tieng_de=tach_tach"], if_any: [], then: "nguyen_nhan.khoi_dong=mon_choi_than_hoac_hong_cu_de", cf_rule: 0.84 },
      { rule_id: "R3_19", vehicle_type: ["xe_so"], priority: 2, hard_rule: false, if_all: ["khoi_dong.tieng_de=tach_tach", "khoi_dong.dap_chan=no_binh_thuong"], if_any: [], then: "nguyen_nhan.khoi_dong=mon_choi_than_hoac_hong_cu_de", cf_rule: 0.8 },
      { rule_id: "R3_03", vehicle_type: ["xe_so", "xe_tay_ga"], priority: 2, hard_rule: false, if_all: ["khoi_dong.de_may=khong_no", "dien.den_pha=mo_yeu"], if_any: [], then: "ket_luan_trung_gian.dien=dien_ap_he_thong_thap", cf_rule: 0.8 },
      { rule_id: "R3_07", vehicle_type: ["xe_so", "xe_tay_ga"], priority: 3, hard_rule: false, if_all: ["ket_luan_trung_gian.dien=dien_ap_he_thong_thap", "khoi_dong.de_may=khong_no"], if_any: [], then: "nguyen_nhan.dien=ac_quy_yeu_hoac_hong", cf_rule: 0.75 },
    ];

    const scenarios = {
      BETA_02: {
        vehicle_type: "xe_so",
        facts: {
          "khoi_dong.de_may=khong_no": 0.95,
          "khoi_dong.tieng_de=tach_tach": 0.9,
          "khoi_dong.dap_chan=no_binh_thuong": 0.9,
          "khoi_dong.tieng_de=quay_yeu": 0.3,
          "dien.den_pha=mo_yeu": 0.3,
        },
      },
      ALPHA_02: {
        vehicle_type: "xe_so",
        facts: {
          "nhien_lieu.tieu_hao=hao_xang": 0.9,
          "dong_co.khoi_po=khoi_den": 0.85,
          "nhien_lieu.loc_gio=ban_nghet": 0.9,
        },
      },
      ALPHA_12: {
        vehicle_type: "xe_so",
        facts: {
          "an_toan.ro_ri=chay_xang_duoi_gam": 1.0,
          "nhien_lieu.tieu_hao=hao_xang": 0.9,
          "dong_co.khoi_po=khoi_den": 0.85,
        },
      },
    };

    function runSim() {
      const sc = scenarios[sel.value];
      const sorted = rules
        .filter((r) => r.vehicle_type.includes(sc.vehicle_type))
        .sort((a, b) => {
          const ha = a.hard_rule ? 0 : 1;
          const hb = b.hard_rule ? 0 : 1;
          if (ha !== hb) return ha - hb;
          if (a.priority !== b.priority) return a.priority - b.priority;
          const ca = a.if_all.length + a.if_any.length;
          const cb = b.if_all.length + b.if_any.length;
          if (ca !== cb) return cb - ca;
          return Math.abs(b.cf_rule) - Math.abs(a.cf_rule);
        });

      const wm = { ...sc.facts };
      const contribs = {};
      const lastInferred = {};
      const lines = [
        `Vehicle Frame: ${sc.vehicle_type} | Conflict-sorted order: ${sorted.map((r) => r.rule_id).join(" -> ")}`,
        "---",
      ];

      let iter = 0;
      while (true) {
        iter += 1;
        const deltas = [];
        for (const r of sorted) {
          let prem = 0.0;
          let matched = false;
          if (r.if_all.length) {
            const vals = r.if_all.map((c) => wm[c]);
            if (vals.every((v) => v !== undefined && v > 0)) {
              matched = true;
              prem = cfAnd(vals);
            }
          } else {
            const vals = r.if_any.map((c) => (wm[c] !== undefined ? wm[c] : 0));
            if (vals.some((v) => v > 0)) {
              matched = true;
              prem = cfOr(vals);
            }
          }
          if (!matched) continue;
          const inf = propagateCf(prem, r.cf_rule);
          if (inf === 0 || lastInferred[r.rule_id] === inf) continue;

          lastInferred[r.rule_id] = inf;
          const oldCf = wm[r.then];
          contribs[r.then] = contribs[r.then] || {};
          contribs[r.then][r.rule_id] = inf;
          let acc = sc.facts[r.then] !== undefined ? sc.facts[r.then] : null;
          for (const val of Object.values(contribs[r.then])) {
            acc = acc === null ? val : combineCf(acc, val);
          }
          wm[r.then] = acc;
          deltas.push([oldCf === undefined ? 0 : oldCf, acc]);
          lines.push(
            `[Iter ${iter}] FIRE ${r.rule_id} (p=${r.priority}, hard=${r.hard_rule}): ` +
              `prem=${prem} * rule=${r.cf_rule} -> ${inf} | ${r.then}: ${oldCf ?? "None"} -> ${acc}`
          );
        }
        if (
          !deltas.length ||
          deltas.every(([o, n]) => isConverged(o, n, iter, 3, 0.01))
        ) {
          lines.push(`--- Converged/halted after iteration ${iter}.`);
          break;
        }
      }

      const diags = Object.entries(wm)
        .filter(([k]) => k.startsWith("nguyen_nhan."))
        .sort((a, b) => b[1] - a[1]);
      lines.push(
        "Final Rankings: " + diags.map(([k, v]) => `${k} (${v})`).join(" | ")
      );
      out.innerHTML = `<div class="mono-log">${lines.join("\n")}</div>`;
    }

    runBtn.addEventListener("click", runSim);
    sel.addEventListener("change", runSim);
    window.addEventListener("kb-lang-changed", runSim);
    runSim();
  }

  /* ------------------------------------------------------------------------
     KB 4 LAB: Backward Chaining (DFS) Visualizer
     ------------------------------------------------------------------------ */
  function initKB4Lab() {
    const goalSel = document.getElementById("kb4-goal");
    const checksWrap = document.getElementById("kb4-checks");
    const out = document.getElementById("kb4-output");
    if (!goalSel || !checksWrap || !out) return;

    const ruleSets = {
      battery: {
        goal: "nguyen_nhan.dien=ac_quy_yeu_hoac_hong",
        vehicle: "xe_tay_ga",
        facts: [
          "khoi_dong.de_may=khong_no",
          "khoi_dong.tieng_de=quay_yeu",
          "dien.den_pha=mo_yeu",
          "dien.coi_xe=keu_yeu_hoac_khan",
        ],
        rules: [
          {
            rule_id: "R3_01",
            vehicle_type: ["xe_so", "xe_tay_ga"],
            if_all: [
              "khoi_dong.de_may=khong_no",
              "khoi_dong.tieng_de=quay_yeu",
              "dien.den_pha=mo_yeu",
            ],
            if_any: [],
            then: "nguyen_nhan.dien=ac_quy_yeu_hoac_hong",
          },
          {
            rule_id: "R3_02",
            vehicle_type: ["xe_so", "xe_tay_ga"],
            if_all: ["dien.den_pha=mo_yeu", "dien.coi_xe=keu_yeu_hoac_khan"],
            if_any: [],
            then: "ket_luan_trung_gian.dien=dien_ap_he_thong_thap",
          },
          {
            rule_id: "R3_03",
            vehicle_type: ["xe_so", "xe_tay_ga"],
            if_all: ["khoi_dong.de_may=khong_no", "dien.den_pha=mo_yeu"],
            if_any: [],
            then: "ket_luan_trung_gian.dien=dien_ap_he_thong_thap",
          },
          {
            rule_id: "R3_07",
            vehicle_type: ["xe_so", "xe_tay_ga"],
            if_all: [
              "ket_luan_trung_gian.dien=dien_ap_he_thong_thap",
              "khoi_dong.de_may=khong_no",
            ],
            if_any: [],
            then: "nguyen_nhan.dien=ac_quy_yeu_hoac_hong",
          },
        ],
      },
      cycle: {
        goal: "nguyen_nhan.dien=A",
        vehicle: "xe_so",
        facts: ["dien.symptom_1=co", "dien.symptom_2=co", "dien.symptom_3=co"],
        rules: [
          {
            rule_id: "R_CYCLE_1",
            vehicle_type: ["xe_so", "xe_tay_ga"],
            if_all: ["ket_luan_trung_gian.dien=B", "dien.symptom_1=co"],
            if_any: [],
            then: "nguyen_nhan.dien=A",
          },
          {
            rule_id: "R_CYCLE_2",
            vehicle_type: ["xe_so", "xe_tay_ga"],
            if_all: ["nguyen_nhan.dien=A", "dien.symptom_2=co"],
            if_any: ["dien.symptom_1=co", "dien.symptom_3=co"],
            then: "ket_luan_trung_gian.dien=B",
          },
        ],
      },
    };

    function renderChecks() {
      const cfg = ruleSets[goalSel.value];
      const defaultChecked =
        goalSel.value === "battery"
          ? new Set(["khoi_dong.de_may=khong_no", "dien.den_pha=mo_yeu"])
          : new Set(["dien.symptom_3=co"]);

      checksWrap.innerHTML = cfg.facts
        .map(
          (f) => `
          <label style="margin-right:10px;">
            <input type="checkbox" class="kb4-fact" value="${f}" ${defaultChecked.has(f) ? "checked" : ""}>
            <code>${f}</code>
          </label>`
        )
        .join("");

      checksWrap.querySelectorAll(".kb4-fact").forEach((cb) => {
        cb.addEventListener("change", runDFS);
      });
      runDFS();
    }

    function runDFS() {
      const cfg = ruleSets[goalSel.value];
      const known = new Set(
        Array.from(checksWrap.querySelectorAll(".kb4-fact:checked")).map(
          (el) => el.value
        )
      );
      const intermediates = new Set(cfg.rules.map((r) => r.then));
      const trace = [];
      const visited = new Set();

      function dfs(goal, depth) {
        const pad = "  ".repeat(depth);
        if (visited.has(goal)) {
          trace.push(`${pad}[SKIP visited] ${goal} (cycle guarded)`);
          return [];
        }
        visited.add(goal);
        trace.push(`${pad}ENTER goal: ${goal}`);
        const missing = [];
        const seen = new Set();
        const matching = cfg.rules.filter(
          (r) => r.then === goal && r.vehicle_type.includes(cfg.vehicle)
        );
        for (const r of matching) {
          trace.push(`${pad}  match ${r.rule_id}`);
          for (const cond of [...r.if_all, ...r.if_any]) {
            if (known.has(cond)) {
              trace.push(`${pad}    [KNOWN] ${cond}`);
              continue;
            }
            if (intermediates.has(cond)) {
              trace.push(`${pad}    [SUBGOAL] ${cond}`);
              for (const q of dfs(cond, depth + 2)) {
                if (!seen.has(q)) {
                  seen.add(q);
                  missing.push(q);
                }
              }
            } else {
              trace.push(`${pad}    [MISSING ROOT] ${cond}`);
              if (!seen.has(cond)) {
                seen.add(cond);
                missing.push(cond);
              }
            }
          }
        }
        return missing;
      }

      const result = dfs(cfg.goal, 0);
      out.innerHTML = `<div class="mono-log">Goal: ${cfg.goal} (${cfg.vehicle})
Returned missing_questions = [${result.map((x) => `"${x}"`).join(", ")}]

DFS Trace:
${trace.join("\n")}</div>`;
    }

    goalSel.addEventListener("change", renderChecks);
    window.addEventListener("kb-lang-changed", runDFS);
    renderChecks();
  }

  /* ------------------------------------------------------------------------
     KB 5 LAB: Rule Validator & 3-Color DFS Cycle Detector Sandbox
     ------------------------------------------------------------------------ */
  function initKB5Lab() {
    const presetSel = document.getElementById("kb5-preset");
    const runBtn = document.getElementById("kb5-run");
    const out = document.getElementById("kb5-output");
    if (!presetSel || !runBtn || !out) return;

    const knownSymptoms = new Set([
      "dong_co.tieng_dong=keu_lach_cach",
      "dong_co.cong_suat=yeu_i_may",
      "nhien_lieu.tieu_hao=hao_xang",
      "dong_co.khoi_po=khoi_den",
      "nhien_lieu.loc_gio=ban_nghet",
    ]);

    const presets = {
      valid: [
        {
          rule_id: "R2_02",
          vehicle_type: ["xe_so", "xe_tay_ga"],
          priority: 2,
          hard_rule: false,
          if_all: ["nhien_lieu.tieu_hao=hao_xang", "dong_co.khoi_po=khoi_den"],
          if_any: [],
          then: "ket_luan_trung_gian.nhien_lieu=hoa_khi_qua_giau_xang",
          cf_rule: 0.85,
          diagnosis_name: "Hoa khi qua giau xang",
          remedy: "Kiem tra loc gio",
          urgency: "trung_binh",
        },
        {
          rule_id: "R2_07",
          vehicle_type: ["xe_so", "xe_tay_ga"],
          priority: 2,
          hard_rule: false,
          if_all: [
            "ket_luan_trung_gian.nhien_lieu=hoa_khi_qua_giau_xang",
            "nhien_lieu.loc_gio=ban_nghet",
          ],
          if_any: [],
          then: "nguyen_nhan.nhien_lieu=tac_ban_loc_gio_dong_co",
          cf_rule: 0.88,
          diagnosis_name: "Tac ban loc gio",
          remedy: "Thay loc gio moi",
          urgency: "thap",
        },
      ],
      bad_types_bounds: [
        {
          rule_id: "R2_ERR",
          vehicle_type: ["xe_so"],
          priority: true, // bool instead of int!
          hard_rule: false,
          if_all: ["nhien_lieu.tieu_hao=hao_xang"],
          if_any: [],
          then: "nguyen_nhan.nhien_lieu=test",
          cf_rule: 1.45,
          diagnosis_name: "Test",
          urgency: "sieu_khan_cap", // missing remedy + bad urgency
        },
      ],
      orphan_dup: [
        {
          rule_id: "R2_DUP",
          vehicle_type: ["xe_so"],
          priority: 2,
          hard_rule: false,
          if_all: ["dong_co.khong_ton_tai=1"],
          if_any: [],
          then: "nguyen_nhan.dong_co=a",
          cf_rule: 0.8,
          diagnosis_name: "A",
          remedy: "R",
          urgency: "cao",
        },
        {
          rule_id: "R2_DUP",
          vehicle_type: ["xe_so"],
          priority: 2,
          hard_rule: false,
          if_all: ["dong_co.tieng_dong=keu_lach_cach"],
          if_any: [],
          then: "nguyen_nhan.dong_co=b",
          cf_rule: 0.8,
          diagnosis_name: "B",
          remedy: "R",
          urgency: "cao",
        },
      ],
      cycle: [
        {
          rule_id: "R_C1",
          vehicle_type: ["xe_so"],
          priority: 2,
          hard_rule: false,
          if_all: ["ket_luan_trung_gian.a=1"],
          if_any: [],
          then: "ket_luan_trung_gian.b=1",
          cf_rule: 0.8,
          diagnosis_name: "B",
          remedy: "R",
          urgency: "thap",
        },
        {
          rule_id: "R_C2",
          vehicle_type: ["xe_so"],
          priority: 2,
          hard_rule: false,
          if_all: ["ket_luan_trung_gian.b=1"],
          if_any: [],
          then: "ket_luan_trung_gian.a=1",
          cf_rule: 0.8,
          diagnosis_name: "A",
          remedy: "R",
          urgency: "thap",
        },
      ],
    };

    function validateMock(rules) {
      const required = [
        "rule_id",
        "vehicle_type",
        "priority",
        "hard_rule",
        "if_all",
        "if_any",
        "then",
        "cf_rule",
        "diagnosis_name",
        "remedy",
        "urgency",
      ];
      const validUrg = new Set(["khan_cap", "cao", "trung_binh", "thap"]);
      const errors = [];
      const seenIds = new Set();

      rules.forEach((r, idx) => {
        const missing = required.filter((f) => !(f in r));
        if (missing.length) {
          errors.push(`[Check 1 - Missing Field] Rule #${idx} (${r.rule_id}): missing ${missing.join(", ")}`);
        }
        if ("priority" in r && (typeof r.priority !== "number" || !Number.isInteger(r.priority))) {
          errors.push(`[Check 1 - Strict Type] Rule '${r.rule_id}': 'priority'=${JSON.stringify(r.priority)} is not strict int (bool rejected!)`);
        }
        if ("cf_rule" in r && (typeof r.cf_rule !== "number" || r.cf_rule < -1 || r.cf_rule > 1)) {
          errors.push(`[Check 2 - CF Bound] Rule '${r.rule_id}': cf_rule=${r.cf_rule} outside [-1.0, 1.0]`);
        }
        if ("urgency" in r && !validUrg.has(r.urgency)) {
          errors.push(`[Check 2 - Urgency] Rule '${r.rule_id}': urgency='${r.urgency}' invalid`);
        }
        if (seenIds.has(r.rule_id)) {
          errors.push(`[Check 3 - Duplicate ID] rule_id '${r.rule_id}' duplicated`);
        } else {
          seenIds.add(r.rule_id);
        }
      });

      const conclusions = new Set(rules.map((r) => r.then));
      const graph = {};
      rules.forEach((r) => {
        for (const c of [...(r.if_all || []), ...(r.if_any || [])]) {
          if (!knownSymptoms.has(c) && !conclusions.has(c)) {
            errors.push(`[Check 4 - Unknown Condition] Rule '${r.rule_id}': '${c}' not in symptoms or rule conclusions`);
          }
          graph[c] = graph[c] || new Set();
          graph[c].add(r.then);
        }
      });

      const state = {};
      const stack = [];
      function dfs(u) {
        state[u] = 1;
        stack.push(u);
        for (const v of graph[u] || []) {
          if (!state[v]) dfs(v);
          else if (state[v] === 1) {
            const cyc = stack.slice(stack.indexOf(v));
            errors.push(`[Check 5 - DFS Cycle] Directed cycle detected: ${[...cyc, cyc[0]].join(" -> ")}`);
          }
        }
        stack.pop();
        state[u] = 2;
      }
      Object.keys(graph).forEach((n) => {
        if (!state[n]) dfs(n);
      });
      return errors;
    }

    function runCheck() {
      const rules = presets[presetSel.value];
      const errs = validateMock(rules);
      const jsonPreview = JSON.stringify(rules, null, 2);
      const isVi = window.getKBLang && window.getKBLang() === "vi";
      const statusText = errs.length === 0
        ? (isVi
            ? "KẾT QUẢ: 0 lỗi ([]). Sẵn sàng gộp vào hệ thống."
            : "RESULT: 0 errors ([]). Ready for production merge.")
        : (isVi
            ? `KẾT QUẢ: Phát hiện ${errs.length} lỗi:\n`
            : `RESULT: ${errs.length} error(s) detected:\n`) +
          errs.map((e, i) => `  ${i + 1}. ${e}`).join("\n");
      out.innerHTML = `<div class="mono-log">${statusText}\n\n--- ${isVi ? "Luật đầu vào" : "Input Rules"} ---\n${jsonPreview}</div>`;
    }

    runBtn.addEventListener("click", runCheck);
    presetSel.addEventListener("change", runCheck);
    window.addEventListener("kb-lang-changed", runCheck);
    runCheck();
  }

  document.addEventListener("DOMContentLoaded", () => {
    initKB1Lab();
    initKB2Lab();
    initKB3Lab();
    initKB4Lab();
    initKB5Lab();
  });
})();
