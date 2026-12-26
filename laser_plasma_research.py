"""HydrogenOrg | Comparative research module V1.0.
Standalone Streamlit page or import render() into an existing app.
All defaults are illustrative, not measured results.
"""
from dataclasses import dataclass
import csv
import io
import math

HHV = 39.4  # kWh/kg H2; reference states: liquid water, H2/O2
LHV = 33.3
WATER = 8.94  # kg stoichiometric water per kg H2

@dataclass(frozen=True)
class Scenario:
    name: str
    plasma: float
    laser: float
    auxiliary: float
    heat: float

    @property
    def electric(self):
        return self.plasma + self.laser + self.auxiliary

    @property
    def total(self):
        return self.electric + self.heat

    @property
    def valid(self):
        return all(math.isfinite(v) and v >= 0 for v in
                   (self.plasma, self.laser, self.auxiliary, self.heat)) and self.total >= HHV

    def metrics(self, hydrogen, fc_efficiency):
        if not self.valid:
            raise ValueError("Incomplete or inconsistent thermodynamic boundary.")
        if not math.isfinite(hydrogen) or hydrogen <= 0 or not 0 <= fc_efficiency <= 100:
            raise ValueError("Invalid common scenario.")
        return dict(route=self.name, status="Illustrative assumption",
                    plasma_kwh_kg=self.plasma, laser_kwh_kg=self.laser,
                    auxiliary_kwh_kg=self.auxiliary, heat_kwh_kg=self.heat,
                    electricity_kwh_kg=self.electric, total_kwh_kg=self.total,
                    hhv_efficiency_pct=100*HHV/self.total,
                    hydrogen_kg_day=hydrogen, total_kwh_day=hydrogen*self.total,
                    electricity_return_over_all_input_pct=LHV*fc_efficiency/self.total)

DEFAULTS = (
    Scenario("A · Argon-steam electrical discharge", 50, 0, 4, 3),
    Scenario("B · Argon-steam RF plasma", 47, 0, 4, 3),
    Scenario("C · Laser-assisted plasma", 44, 6, 4, 3),
)

def water_balance(hydrogen, recovery_pct):
    if not math.isfinite(hydrogen) or hydrogen <= 0 or not 0 <= recovery_pct <= 100:
        raise ValueError("Invalid water balance.")
    gross = hydrogen * WATER
    captured = gross * recovery_pct / 100
    return gross, captured, gross-captured

def csv_export(scenarios, hydrogen, recovery, fc):
    gross, captured, net = water_balance(hydrogen, recovery)
    rows = [dict(s.metrics(hydrogen, fc), water_recovery_pct=recovery,
                 water_reacted_kg_day=gross, water_captured_kg_day=captured,
                 water_minimum_replacement_kg_day=net) for s in scenarios]
    f = io.StringIO()
    writer = csv.DictWriter(f, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    return f.getvalue()

def render():
    import streamlit as st
    st.header("HydrogenOrg · Laser & Plasma Research")
    st.caption("Research comparator V1.0 · Conceptual energy and mass balance")
    st.info("Editable assumptions, not measured reactor performance. All routes are compared at the same purified H₂ output and external system boundary.")
    a, b, c = st.columns(3)
    hydrogen = a.number_input("Hydrogen (kg/day)", .01, 100000., 10., .01, key="hlpr_h2")
    recovery = b.slider("End-use water recovery (%)", 0, 100, 90, key="hlpr_water")
    fc = c.slider("Fuel-cell electricity efficiency (% LHV)", 0, 100, 50, key="hlpr_fc")

    st.subheader("Energy inputs per kg of net hydrogen")
    cols = st.columns(3)
    scenarios = []
    for i, (col, default) in enumerate(zip(cols, DEFAULTS)):
        with col:
            st.markdown("**" + default.name + "**")
            plasma = st.number_input("Plasma electricity (kWh/kg)", 0., 10000., float(default.plasma), .1, key=f"hlpr_plasma_{i}")
            laser = st.number_input("Laser wall-plug electricity (kWh/kg)", 0., 10000., float(default.laser), .1, disabled=i != 2, key=f"hlpr_laser_{i}")
            auxiliary = st.number_input("Auxiliary electricity (kWh/kg)", 0., 10000., float(default.auxiliary), .1, key=f"hlpr_aux_{i}")
            heat = st.number_input("Imported heat (kWh/kg)", 0., 10000., float(default.heat), .1, key=f"hlpr_heat_{i}")
            s = Scenario(default.name, plasma, laser if i == 2 else 0, auxiliary, heat)
            scenarios.append(s)
            st.metric("Total imported energy", f"{s.total:.2f} kWh/kg")
            if s.valid:
                m = s.metrics(hydrogen, fc)
                st.metric("HHV energy efficiency", f"{m['hhv_efficiency_pct']:.1f}%")
                st.caption(f"Electricity: {s.electric:.2f} kWh/kg · Daily total: {s.total*hydrogen:.1f} kWh")
                st.caption(f"Electricity returned / all imported energy: {m['electricity_return_over_all_input_pct']:.1f}%")
            else:
                st.error("Below 39.4 kWh/kg or invalid inputs: review energy boundary.")
    if all(s.valid for s in scenarios):
        baseline, _, hybrid = scenarios
        delta = baseline.total - hybrid.total
        if abs(delta) < 1e-9:
            st.info("Laser vs reference: break-even under these assumptions.")
        elif delta > 0:
            st.success(f"Laser vs reference: hypothetical saving {delta:.2f} kWh/kg ({100*delta/baseline.total:.1f}%).")
        else:
            st.warning(f"Laser vs reference: {abs(delta):.2f} kWh/kg more imported energy.")
        import pandas as pd
        st.bar_chart(pd.DataFrame({"Total imported energy (kWh/kg)": [s.total for s in scenarios]}, index=[s.name for s in scenarios]))
        st.download_button("Export CSV", csv_export(scenarios, hydrogen, recovery, fc), "HydrogenOrg_laser_plasma_comparison.csv", "text/csv", key="hlpr_csv")
    else:
        st.warning("Comparison and CSV paused until the energy boundary is consistent.")

    st.subheader("Water balance at end use")
    gross, captured, net = water_balance(hydrogen, recovery)
    for col, label, value in zip(st.columns(3), ["Water reacted (theoretical minimum)", "Water captured", "Minimum replacement water"], [gross, captured, net]):
        col.metric(label, f"{value:.2f} kg/day")
    st.caption("Excludes extra water for cooling, treatment and purge losses. Oxygen is assumed safely separated. This is not a reactor operating design.")

    st.subheader("Sustainable fusion research (separate scientific pathway)")
    st.markdown("Nuclear fusion changes nuclei, unlike water splitting. Compare lifecycle resource demand, environmental impacts, product stability, radiation and net plant electricity. The principal product of proton–boron-11 fusion is helium; the technology remains a research pathway with substantial net-energy challenges. No operational fusion design or performance prediction is included.")

    with st.expander("Scientific boundaries and references"):
        st.markdown("""
- HHV = 39.4 kWh/kg H₂; LHV = 33.3 kWh/kg H₂.
- Imported heat is included as energy, not exergy; internal heat recovery reduces imports and cannot be counted twice. Include separation, cooling, steam preparation and compression in the agreed system boundary.
- Total energy below HHV indicates missing energy or incompatible reference states, not an energy gain.
- NIST [Water thermochemistry](https://webbook.nist.gov/cgi/cbook.cgi?ID=C7732185&Mask=381F).
- [Plasma mediated water splitting for hydrogen production](https://doi.org/10.1088/2515-7655/adafdb), 2025.
- Gu et al., [Direct Hydrogen Production Promoted by Laser-Induced Water Plasma](https://doi.org/10.1021/acs.nanolett.4c02996), 2024 (computational study).
- [DOE fusion fuel options](https://www.energy.gov/science/doe-explainsdeuterium-tritium-fusion-fuel).
- Fulvio Jacocagni, [Plasma Traction System](https://patents.google.com/patent/WO2020089663A1/en), published patent application; PerpETuUM, 25 June 2020, pp. 2 and 4.
""")

if __name__ == "__main__":
    render()
