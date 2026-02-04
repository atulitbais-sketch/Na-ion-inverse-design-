from mp_api.client import MPRester
import pandas as pd

API_KEY = "urAPI"

TRANSITION_METALS = {"Fe", "Mn", "V", "Cr", "Co", "Ni", "Ti"}
FRAMEWORK_ANIONS = {"O", "S", "P", "F", "C", "N"}

DIFFUSION_BARRIERS = {
    "Prussian Blue": 0.25,
    "NASICON": 0.30,
    "Layered Oxide": 0.45,
    "Polyanionic": 0.55,
    "Framework": 0.60
}

rows = []

with MPRester(API_KEY) as mpr:
    results = mpr.materials.summary.search(
        elements=["Na"],
        fields=[
            "material_id",
            "formula_pretty",
            "structure",
            "energy_above_hull",
            "formation_energy_per_atom",
            "band_gap",
            "symmetry"
        ]
    )

    for r in results:
        structure = r.structure
        symmetry = r.symmetry
        composition = structure.composition

        el_amt = composition.get_el_amt_dict()
        elements = set(el_amt.keys())

        na_atoms = el_amt.get("Na", 0)
        total_atoms = sum(el_amt.values())
        na_fraction = na_atoms / total_atoms if total_atoms > 0 else None

        # ---------------- FILTERS ----------------
        if "Na" not in elements:
            continue
        if not any(tm in elements for tm in TRANSITION_METALS):
            continue
        if not any(a in elements for a in FRAMEWORK_ANIONS):
            continue
        if len(elements) < 3:
            continue
        if r.energy_above_hull is None or r.energy_above_hull > 0.05:
            continue
        if na_fraction is None or not (0.1 <= na_fraction <= 0.6):
            continue

        # ---------------- STRUCTURE FAMILY ----------------
        structure_family = "Framework"
        if {"C", "N"}.issubset(elements):
            structure_family = "Prussian Blue"
        elif "P" in elements and "O" in elements:
            structure_family = "NASICON"
        elif "S" in elements and "O" in elements:
            structure_family = "Polyanionic"
        elif "O" in elements and any(tm in elements for tm in {"Fe", "Mn", "Co", "Ni"}):
            if symmetry and symmetry.crystal_system:
                cs = str(symmetry.crystal_system).lower()
                if "hexagonal" in cs or "trigonal" in cs:
                    structure_family = "Layered Oxide"

        # ---------------- DERIVED FEATURES ----------------
        num_na_sites = na_atoms
        volume_per_atom = structure.lattice.volume / total_atoms

        try:
            molar_mass = composition.weight
            theoretical_capacity = (na_atoms * 96485) / (3.6 * molar_mass)
        except:
            theoretical_capacity = None

        try:
            avg_na_voltage = -r.formation_energy_per_atom / na_fraction
            avg_na_voltage = max(1.5, min(avg_na_voltage, 4.2))
        except:
            avg_na_voltage = None

        energy_density = (
            avg_na_voltage * theoretical_capacity
            if avg_na_voltage and theoretical_capacity else None
        )

        na_diffusion_barrier = DIFFUSION_BARRIERS.get(structure_family, 0.6)

        rows.append({
            "material_id": r.material_id,
            "chemical_formula": r.formula_pretty,
            "elements": ",".join(sorted(elements)),
            "na_fraction": na_fraction,
            "num_na_sites": num_na_sites,
            "volume_per_atom": volume_per_atom,
            "structure_family": structure_family,
            "battery_role": "cathode",
            "crystal_system": str(symmetry.crystal_system) if symmetry else None,
            "spacegroup": symmetry.symbol if symmetry else None,
            "formation_energy_per_atom": r.formation_energy_per_atom,
            "energy_above_hull": r.energy_above_hull,
            "band_gap": r.band_gap,
            "avg_na_voltage_V": avg_na_voltage,
            "theoretical_capacity_mAh_g": theoretical_capacity,
            "energy_density_Wh_kg": energy_density,
            "na_diffusion_barrier_eV": na_diffusion_barrier,
            "structure_json": structure.as_dict()
        })

df = pd.DataFrame(rows)
df.to_csv("na_ion_inverse_design_dataset.csv", index=False)

print("✅ Sodium-ion inverse design dataset created")
print("📊 Dataset size:", df.shape)
print(df["structure_family"].value_counts())
