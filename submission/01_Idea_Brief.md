# ViperBinder — Idea brief

**Round 1, Campus to Cloud Hackathon (AWS).** A ranked, cross-reactive atlas of computational binder candidates for toxins in Indian viper venoms.

> ViperBinder is a computational research tool. It ranks protein candidates for laboratory testing. It does not provide a therapeutic, a dose, a treatment plan or a clinical recommendation. No neutralisation or efficacy is claimed. Any wet-lab follow-up requires institutional biosafety review and the relevant permits.

## The problem

Snakebite is a neglected tropical disease with a heavy burden in India. A 2026 national cross-sectional survey recorded 7,094 bites and a mortality rate of 0.33 per 100,000; a nationally representative mortality study estimates about 58,000 deaths a year, with most deaths occurring outside hospital. Current antivenom is made from the plasma of immunised animals. It works unevenly across toxins, can cause serum reactions (17.2% of treated patients in the 2026 survey), and depends on a cold chain.

Viper venoms are a major cause of bleeding and clotting damage. *Daboia russelii* (Russell's viper) and *Echis carinatus* (saw-scaled viper) are two of the most important species; pit vipers such as *Craspedocephalus gramineus* add regional burden. De novo protein design has produced small binders against elapid three-finger toxins, but viper venoms have had much less computational attention, and there is no public, ranked, cross-reactive binder atlas for Indian viper toxins.

The gap is not a lack of design tools. It is a lack of a curated, comparable, filterable set of candidates with the evidence and the caveats in one place.

## Who it helps

The primary user is a structural biology or antivenom R&D group. They want a shortlist of binder candidates for synthesis and binding assays, and they care about target choice, predicted interface score, stability, expression and cross-reactivity. The secondary user is a reviewer who needs to understand the problem, the pipeline, the evidence and the limits in under three minutes. Patients and clinicians are explicitly not users: the app gives no medical advice.

## How the app works

1. Pick one of five toxins from three Indian viper species. Each target shows its structure source, toxin family, hotspot residues and the reason for those hotspots.
2. Rank candidates by predicted interface score, stability and cross-reactivity, or change the weights. The component scores are always visible; the final score is their weighted sum.
3. Open a candidate to see the predicted complex in 3D, the sequence, pLDDT, ipTM, ipSAE, interface area, net charge, cysteine count and the eleven-column cross-reactivity heatmap.
4. Add up to ten candidates to a shortlist, copy a share link, or print a comparison report with the caveat.

## What is new

- It is specific to Indian viper venoms: three species, five toxins, and homologue columns chosen for Indian and Asian vipers.
- It shows cross-reactivity, not a single target, and it exposes the component scores, weights and filters.
- Every number is traceable to a structure or a recorded pipeline output. The design run, the seeds, the tool versions and the hardware are recorded in `pipeline/README.md`.
- It states the computational limits instead of hiding them. Interface confidence below the Round 1 floor is flagged, not deleted.

## What the Round 1 build proves

- A complete, reproducible pipeline can go from public structures to a ranked atlas offline: five targets, 30 exported candidates, eleven cross-reactivity columns, predicted complexes and a working app (built and tested locally; the AWS URL is pending account credentials).
- The atlas is packaged to run as a static site on S3 + CloudFront with a FastAPI Lambda for the shortlist and filters; the package and deploy script are in the repository, and the live URL is the remaining external step.
- The bottleneck is measurable: rigid scaffold docking plus ProteinMPNN produces real complexes, but the predicted interface confidence is low to moderate. That is the honest result, and it defines the next step.

## The next step

1. Replace the scaffold-docking step with RFdiffusion or BoltzGen backbone generation, conditioned on the same hotspots, and keep the rest of the pipeline.
2. Run Boltz-2 with full MSAs and multiple diffusion samples per design; filter at ipTM ≥ 0.6.
3. Pick the top 10 candidates, order synthetic genes, and run a binding assay (BLI or SPR) against the five toxins and the homologue panel.
4. Only after a binding hit, discuss neutralisation with a collaborating lab, under institutional biosafety review and the relevant permits.

## Sources

RCSB PDB 1FB2, 9CLP, 1OZ6, 1OQS, 1RO3, 3S9A, 1Q6V, 1XXS, 1PP2; AlphaFold DB P20476 and P17495; UniProt P59071, Q90495, Q7T3S7, P20476, P17495, P31100, P17347, P18965; ICMR National Task Force snakebite survey (2026); Suraweera et al., eLife 2020; WHO snakebite fact sheet. Full links and access dates: `data/sources.md`.
