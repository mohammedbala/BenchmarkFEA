# Open questions

Every place where an opened reference or AISC 360-22 was silent or ambiguous, and every policy decision that
belongs to the project owner, collected from the build and review reports of the project, the reading notes of
the references and the READMEs of the verification problems, with duplicates merged.

The rule of the project is: **do not guess.** So for each question the software does one of three things, and
the entry says which:

* reports the affected check as *not checked* (the member is then `incomplete`), or refuses the model;
* quarantines or excludes the affected verification problem, with a written diagnosis;
* follows one stated reading, which is written in the output or in the document named — these are the entries
  to look at first, because a different answer changes results.

Nothing here has been decided by anyone outside the project, and none of the readings is endorsed by the
publisher of any reference.

Each entry gives: the question; **Where** it arises; what the software does **Now**; and what an answer would
**Change**. Source paths that begin with `design/`, `solve/`, `verify/`, `crosscheck/`, `bench/`, `oracle/` or
`schema/`, and bare module names such as `shapes.py`, are under `src/benchfea/`; document names are under `docs/`.

149 questions in 10 groups. The numbers are labels, not an order: Q127 stands in group D, next to the other questions on published sources.

## Decisions needed

The most consequential first. Each line points to the full entry.

1. **Q63** — The second-order rule of tier C. It decides whether second-order references exist and how loose "verified" is for them. A new rule was put in while this file was written; it needs confirmation.
2. **Q64** — Printed-precision policy against hand-rounded textbook values: 18 McGuire/Gallagher/Ziemian problems are quarantined only for this.
3. **Q67** — Tier F granularity and coverage: as it stands the generated models with a verified design reference are the plane frames of wide-flange members; no model of the three-dimensional families has one (Q126), so the design content of the benchmark is narrow. All of it rests on clause items whose Design Examples evidence can be re-run only with the shapes database (Q121, Q122).
4. **Q69** — Whether problems recomputed from a published statement are tier A or tier B (30 problems).
5. **Q127** — Whether the few listed values of a shape that a published problem names may be committed; until then 42 problems (AISC Commentary, Design Examples frame) run only for a user who has the shapes database (Q70, Q83).
6. **Q71** — Whether the tableau solver becomes a required tier — the only protection against an input-interpretation error shared by all other routes.
7. **Q1** — Slenderness limits: advisory (as now) or pass/fail.
8. **Q2** — Notional loads without a storey concept: confirm or replace the per-node rule.
9. **Q43** — Rigid links and diaphragms in second order: include the missing term (7.6 % on one test model) or keep the linear constraint.
10. **Q6** — Design on first-order results: `conditional`, `incomplete`, or amplification by B1/B2.
11. **Q34** — Torsion in I-shapes and built-up boxes (Section H3.3) is outside the implemented scope and blocks the design reference of every space-frame model (Q126): warping torsion in the analysis, a torsional release of such members in the generators, or a rule of the owner. H3.1 and H3.2 (HSS) are implemented; their open readings are Q136 to Q142. Warping torsion is now in the analysis as an option; what is still needed before H3.3 can be implemented and such models published are the decisions **Q143 to Q149** (group J): the buckling stress of Eq. H3-9 (Q143), when H3.3 applies and which stresses enter (Q144), its place beside H1 and Chapter G (Q145), the tier F evidence from Example H.6 (Q146), tier C for models with warping (Q147: one substitution passed a pilot, the other failed), first-order torsion in a second-order analysis (Q148) and three source questions (Q149).
12. **Q46** — Truss-type members refusing the analysis at their own Euler load.
13. **Q87** — Large-displacement published results (Ziemian): accept the engine's small-displacement theory with these 12 problems quarantined, or ask for a large-displacement option.
14. **Q42** — The shear formulation in second order (Engesser, as implemented, or Haringx).
15. **Q72** — Buckling factors: publishable without a second independent solver, or not at all.
16. **Q101** — The split rule: the dataset was rebuilt under the new rule; confirm the rule.
17. **Q107** — The licence: an MIT licence file was added and no decision of the owner on it is recorded; confirm it or choose another.
18. **Q83** — AISC Design Examples C.1A–C, after the decision to accept shear deformation there: shear modulus 11,200 ksi (as the Specification states, used now) or E / 2.6, and the ASD loads as printed or unrounded — each decides one first-order target by 0.000011 in, so `c1b-first-order-asd` is quarantined; and whether the four second-order results, which are not reproduced, are kept as quarantined targets.

## A. AISC 360-22 interpretation

Places where the Specification is silent or can be read in more than one way for an automated member check. Section and equation numbers are those of ANSI/AISC 360-22.

**Q1. Slenderness limits: advisory or pass/fail?**
The limits L/r ≤ 300 (tension) and Lc/r ≤ 200 (compression) appear only in User Notes. Should exceeding them fail a member, warn, or be ignored — and with which length and which radius of gyration?
- **Where:** D1 and E2 User Notes; `design/aisc360_22/d_tension.py`, `e_compression.py`.
- **Now:** Reported as an advisory check with the limit from `maxSlendernessTension` / `maxSlendernessCompression` (defaults 300 / 200); it never changes the member status. Tension uses the design member length and the smaller radius; compression uses KL/r per axis.
- **Change:** With "pass/fail" slender bracing members would become `fail`; generated models and design tasks would change; tier F would need coverage of the limit.

**Q2. Notional loads without a storey concept.**
Eq. C2-1 defines the notional load at a *level* from the gravity load at that level. A general frame model has no levels. What is Y_i at a node, should non-gravity load cases be excluded, is a net uplift clamped to zero, in which direction(s) do the loads act in 3D, and are they applied at supported nodes?
- **Where:** C2.2b, Eq. C2-1; `solve/nonlinear.py` (`notional_forces`); THEORY.md 14.
- **Now:** Per node: coefficient × α × the signed net downward component of *all* loads of the combination applied at that node; member loads go to the member's two end nodes by the lever rule (rigid offsets ignored in the lever arms); an uplift node gets a load against the direction; one user-given horizontal direction per combination; applied at supported nodes too, so the reactions contain the notional base shear. The input format cannot mark a load case as gravity.
- **Change:** Any other reading changes every analysis result of a combination with notional loads, and the tier-C recomputation of the notional loads.

**Q3. τ_b: which axial force, and on which stiffness?**
C2.3(b) makes τ_b depend on the required axial strength, which depends on the analysis. Is P_r taken per analysis member, per design member or per piece; the maximum along the member; from the iterated second-order analysis or from a first-order one? The Commentary writes the reduced axial stiffness with τ_b, the Specification puts τ_b on the flexural stiffness only. For slender-element sections the Specification uses the effective area in P_ns.
- **Where:** C2.3(b), Eq. C2-2a/b and its Commentary; THEORY.md 14.
- **Now:** One τ_b per analysis member from its largest compression in the analysis itself (at α × loads), updated every iteration; τ_b on EI only (the Specification's wording), 0.8 on the other stiffnesses; P_ns = F_y × gross area with the material's F_y; refused when αP_r ≥ P_ns.
- **Change:** Results of every combination with `tau_b: computed`. Using the effective area needs the design module's section classification inside the analysis, which the architecture forbids today.

**Q4. Which members get the 0.8 stiffness reduction?**
C2.3(a) requires the reduction for members that contribute to the stability of the structure and permits it for all. Who decides?
- **Where:** C2.3(a); `analysis.stiffnessReduction.members`.
- **Now:** The user lists the members; the default is all members.
- **Change:** Nothing in the code; a benchmark rule would be needed if generated models are to use partial lists.

**Q5. Buckling analysis of a combination with stiffness reduction.**
Should a linear buckling analysis use the nominal stiffness always, or the reduced stiffness of the combination it refers to?
- **Where:** C2.3; `solve/buckling.py`; THEORY.md 11, 16.
- **Now:** Reduced stiffness (0.8 and τ_b) frozen at the reference loads; slack set of one-sided members frozen likewise.
- **Change:** Buckling factors of such combinations (by the factor of the reduction).

**Q6. Design on first-order results: `conditional`, `incomplete`, or amplified?**
The Specification requires second-order effects in the required strengths. When a strength combination was analysed first order, is `conditional` the right member status, or should members in compression be `incomplete`? Should the Appendix 8 amplifier B1 be offered as an opt-in?
- **Where:** C1, Appendix 8; `design/__init__.py` (`analysis_basis`).
- **Now:** Status at best `conditional`, with warnings; B1 and B2 are never applied; the design variables `Cmx`, `Cmy`, `sideswayInhibited`, `role` exist in the schema and are used by no check.
- **Change:** The status of every first-order design run; whether those four variables are implemented or removed from the format.

**Q7. Appendix 8 as a reference method.**
B1 needs C_m (undefined for general transverse loading), is undefined when αP_r ≥ P_e1, and applies to an unspecified moment along the member; B2 needs storeys, storey shear and the moment-frame share. Are Appendix 8 results acceptable as benchmark references at all?
- **Where:** Appendix 8, Eq. A-8-1 to A-8-8.
- **Now:** Not applied. Eq. A-8-3, A-8-4 and A-8-5 exist as plain functions, reproduced against one Design Example.
- **Change:** Whether B1/B2 are implemented; needs a storey concept in the input format (see the input-format group).

**Q8. Effective length method (Appendix 7).**
Appendix 7 requires K from a sidesway buckling analysis without prescribing a method; the Commentary's methods give different K. In Eq. A-7-3 the minimum additional lateral load is printed without α while the first term has it: for ASD is the minimum 0.0042 Y_i or 0.0042 α Y_i?
- **Where:** Appendix 7, 7.2 and 7.3, Eq. A-7-3; `verification/problems/aisc-de/` (Example C.1C).
- **Now:** K factors are user inputs and are never computed or changed; warnings are given for K < 1 and for K = 1 without the direct-analysis settings. The first-order method of 7.3 is not implemented; the Example C.1C problems enter the lateral load as the example prints it.
- **Change:** Whether K is ever computed; the loads of the C.1C problems under ASD.

**Q9. ASD: the 1.6 load multiplier.**
C2.1(d) analyses ASD combinations at 1.6 × the loads and divides the results by 1.6. Is the Commentary's alternative acceptable instead, and does α also multiply imposed support displacements?
- **Where:** C2.1(d); `analysis.alpha`; CROSSCHECK.md (prepare).
- **Now:** α multiplies every load including imposed displacements, results are divided by α; the user sets α; the design module warns for ASD with α ≠ 1.6.
- **Change:** Second-order ASD results with imposed displacements.

**Q10. Direct modelling of imperfections.**
C2.2a gives no magnitude or pattern for modelled imperfections (1/500 appears only in C2.2b and User Notes), and member out-of-straightness is not quantified.
- **Where:** C2.2a.
- **Now:** Not modelled. Only notional loads are available; a user can shift node coordinates by hand.
- **Change:** A new input feature; no present result.

**Q11. E4: when does torsional buckling apply to doubly symmetric members?**
E4 applies "when the torsional unbraced length exceeds the lateral unbraced length" without naming which lateral length, and names "certain" built-up members without saying which. The User Note table of E1 lists flexural buckling only for hollow sections, but the text of E4 does not exclude closed sections.
- **Where:** E4 first paragraph, Table User Note E1.1, E3 User Note; `design/aisc360_22/e_compression.py` (`e4_scope`).
- **Now:** Evaluated for built-up I-shapes and boxes always; for rolled I-shapes and hollow sections only when L_z exceeds the smaller of L_x, L_y or K_z L_z exceeds a lateral effective length; skipped otherwise, with the reason recorded. An earlier build evaluated it for every member, which made it govern by up to 0.35 % for some column proportions and blocked tier F for every I-shaped column.
- **Change:** The governing compression limit state and P_c in H1 for short columns; how many generated models can have a verified design reference.

**Q12. E3: which branch test is normative?**
E3 states the inelastic/elastic limit both as Lc/r ≤ 4.71√(E/Fy) and as Fy/Fe ≤ 2.25; the two differ slightly (4.71²/π² = 2.2477).
- **Where:** E3, Eq. E3-2 / E3-3.
- **Now:** Lc/r for flexural buckling, Fy/Fe for torsional buckling; a note is added when the two tests disagree (effect below 0.05 %).
- **Change:** Nothing above 0.05 %.

**Q13. E7: effective area details.**
(a) Is the effective area computed per buckling mode with that mode's F_n, or once with the governing F_n? (b) Table E7.1 prints rounded c2 values that differ from Eq. E7-4. (c) No cap b_e ≤ b is stated. (d) Eq. E7-7 gives A_e > A_g just above D/t = 0.11E/Fy. (e) D/t ≥ 0.45E/Fy has no provision.
- **Where:** E7.1, Table E7.1, Eq. E7-3, E7-4, E7-7.
- **Now:** (a) per limit state with its own F_n; (b) the rounded table values, as the Design Examples use; (c) b_e capped at b; (d) A_e capped at A_g; (e) `notChecked`.
- **Change:** Capacities of slender-element columns by 0.1–1 %.

**Q14. Safety factors: printed 1.67 or 1.5/φ?**
The printed Ω values (1.67, 2.00, 1.50) differ from 1.5/φ by up to 0.2 %.
- **Where:** B3.2 and each chapter; Commentary to B3.
- **Now:** The printed values.
- **Change:** Every ASD capacity by up to 0.2 %.

**Q15. E and G: no value is enforced, and the US and SI values are not exact conversions.**
The Specification prints 29,000 ksi and 200 000 MPa (11,200 ksi and 77 200 MPa). Should the design module insist on them, and must results agree between unit systems?
- **Where:** Symbol lists of E3, E4, F2; `designparams.py`.
- **Now:** E and G come from the material (or from design variables that override them for the checks only); nothing is enforced. A warning exists when G and Poisson's ratio are inconsistent.
- **Change:** Whether a model with another E is `refused` by the design module.

**Q16. Classification exactly at a limit.**
No tolerance is given for a width-to-thickness ratio equal to λ_p or λ_r in floating point.
- **Where:** B4.1.
- **Now:** Equal to the limit is the favourable class; no tolerance.
- **Change:** The class of sections built exactly on a limit (the generators' catalogue avoids them only by chance).

**Q17. Web depth h of rolled I-shapes.**
h is the clear distance between flanges less the fillets; the Specification does not say which tabulated fillet dimension to use, nor what to do when only d, bf, tf, tw are known.
- **Where:** B4.1b; `design/section.py`.
- **Now:** Database shape: h = d − 2 k_des, and web checks are `notChecked` without that column. `type: I` with radius r: h = d − 2t_f − 2r. With r = 0 the shape is treated as welded (h = d − 2t_f) with a warning.
- **Change:** Web classification, shear and slender-web compression of rolled shapes.

**Q18. Hollow sections: design thickness, corner radius, flat width.**
The design wall thickness (0.93 t or t) depends on the production standard, which is not a geometric property; the corner radius is "if known"; tabulated b/t ratios may or may not take precedence. Round-section provisions are permitted for one pipe grade only by a User Note.
- **Where:** B4.1b(d), B4.2.
- **Now:** The thickness in the file is used as the design thickness (0.93 never applied, stated in the output); flat width = outside − 3t; tabulated ratios are used when a section is built through the Python interface; any `pipe` is a round hollow section.
- **Change:** Classification and capacities of hollow sections; needs a format field (input-format group).

**Q19. Net area and shear lag factor.**
A frame model has no connection data. Should rupture be checked with defaults, require input, or be skipped?
- **Where:** D2(b), D3, Table D3.1, B4.3.
- **Now:** A_n = A_g and U = 1.0 by default, reported as defaults (the unconservative end); Table D3.1 and B4.3b are not evaluated.
- **Change:** Tension rupture capacities; whether a member without A_n and U is `incomplete`.

**Q20. G2.1(b) for a rolled shape that fails G2.1(a).**
The web depth for G2.1(b) is worded for built-up sections only.
- **Where:** G2.1.
- **Now:** The h of G2.1(a) is reused, with a note.
- **Change:** Shear capacity of rolled shapes with slender webs (rare).

**Q21. Shear in the minor direction; shear in two directions.**
G4 and G6 imply but do not state the rule for the other wall pair / the two flanges; no interaction is given for simultaneous shear in two directions; for round sections the use of the resultant shear is natural but not stated.
- **Where:** G4, G5, G6.
- **Now:** G4 with the other wall pair; G6 as twice Eq. G6-1; each direction checked separately; round sections on the resultant shear.
- **Change:** Shear ratios under biaxial shear.

**Q22. G5: L_v when the shear never vanishes.**
L_v is the distance from maximum to zero shear; it is undefined for constant shear and ambiguous with several zeros.
- **Where:** G5, Eq. G5-2a.
- **Now:** Found by a piecewise-linear zero crossing of the station shears; when the shear never vanishes Eq. G5-2a is not credited (lower-bound capacity).
- **Change:** Shear capacity of round members with constant shear.

**Q23. Which brace points count against lateral-torsional buckling?**
L_b is defined by braces against lateral displacement of the compression flange *or* twist. Do `bracing.torsion` points count? Does a brace on the tension flange?
- **Where:** F2.2 definition of L_b; `design/aisc360_22/f_flexure.py` (`ltb_segments`).
- **Now:** Only `bracing.topFlange` / `bottomFlange` on the flange that is in compression; member ends are brace points; torsional braces and tension-flange braces are not counted.
- **Change:** LTB capacities of members with torsional bracing; the design-variable curve balls.

**Q24. C_b where the Specification gives no rule.**
(a) L_b given as a length without brace positions; (b) moment reversal inside a segment braced on one flange; (c) a segment with zero moment (Eq. F1-1 is 0/0); (d) free ends and overhangs other than the one cantilever case of F1.
- **Where:** F1, Eq. F1-1.
- **Now:** (a) C_b = 1.0 unless given, with the largest member moment; (b) fall back to the segment between points where both flanges are braced; (c) a segment without moment is not checked; (d) only a cantilever with a built-in support is checked (C_b = 1.0, warping restraint there *assumed*), any other free end is `notChecked` unless C_b is given. These are engine rules. An earlier build took a rounding-error moment at a pinned end as a sign change in (b); forces below 10⁻⁹ of the member's scale are now zero (`design/demands.py`).
- **Change:** Whether (a) and (b) should be `notChecked` instead; LTB ratios of braced beams.

**Q25. Load height.**
Loads applied above the shear centre (top-flange loading) reduce the LTB strength; the Specification has no equation, only a Commentary remark.
- **Where:** Commentary to F1.
- **Now:** Not considered anywhere; stated as a limit.
- **Change:** Needs an input field and a rule from an opened source.

**Q26. F7.2(c): effective section modulus of a slender flange.**
The Specification defines the effective width only; the method for S_e (neutral-axis shift or not) is not prescribed.
- **Where:** F7.2(c), Eq. F7-3 to F7-5.
- **Now:** Ineffective width removed from both flanges, no neutral-axis shift (the simpler, conservative alternative; reproduces Design Example F.8B).
- **Change:** Flexural capacity of slender-flange boxes by about 2 %.

**Q27. F7.3(c): slender webs of boxes.**
Eq. F7-7 refers to the reduction factor of F5, written for I-shapes with h_c/t_w; whether the cap a_w ≤ 10 applies to boxes is not stated.
- **Where:** F7.3(c), Eq. F7-7, F5-6.
- **Now:** `notChecked`.
- **Change:** Whether the check is implemented.

**Q28. F7.4: lateral-torsional buckling of rectangular sections about which axis?**
The text does not restrict LTB to major-axis bending; only a User Note says it does not occur for square sections or minor-axis bending.
- **Where:** F7.4, Eq. F7-8 to F7-11.
- **Now:** Checked only for bending about local z when I about z is the larger; a rectangular section bent about local y as its strong axis is `notChecked`.
- **Change:** Coverage of rolled-90° boxes.

**Q29. Eq. F2-7 and the warping constant.**
r_ts needs C_w; the User Note alternatives are advisory. Which is the reference when C_w is not tabulated? Eq. F2-2 and F2-3 meet only within about 0.1 % at L_b = L_r because of the printed coefficients.
- **Where:** F2.2, Eq. F2-4 to F2-7.
- **Now:** r_ts from Eq. F2-7 with the section's C_w (for a parametric I-shape the thin-wall formula), or the tabulated r_ts when given. No smoothing at L_r.
- **Change:** LTB capacities by a fraction of a percent. Tier-F coverage of Eq. F2-7 now exists, through Design Examples F.1-2B and F.1-3B run with the user-supplied shapes database (Q121, Q122); the design references of the committed dataset depend on it.

**Q30. F3.2 for rolled shapes.**
Eq. F3-2 uses k_c although the rolled-flange limit of Table B4.1b has none; the strength steps slightly at the slender limit.
- **Where:** F3.2, Eq. F3-2.
- **Now:** As printed.
- **Change:** Nothing practical (no rolled shape has a slender flange in the usual grades).

**Q31. H1: where is the interaction checked, and with which strengths?**
Are P_r, M_rx, M_ry the maxima along the member (possibly at different sections) or concurrent values at each section, and which M_c (governed by LTB of one segment) pairs with which section?
- **Where:** H1.1, Eq. H1-1a/b; `design/aisc360_22/h_combined.py`.
- **Now:** Concurrent forces at every station and at the stationary points between stations, against the member-governing strengths: P_c = lowest of all compression limit states (including torsional buckling), M_c = lowest flexural strength over all LTB segments. Conservative.
- **Change:** H1 ratios of long members with several unbraced segments (lower with segment-wise pairing).

**Q32. H1 for round sections.**
H1-1 sums the two moment ratios; whether the resultant moment may be used for a round section is not stated.
- **Where:** H1.1; F8.
- **Now:** The resultant moment (one flexural term).
- **Change:** H1 ratios of round members under biaxial bending (up to a factor √2 lower than the sum).

**Q33. H1.2 and H1.3 options.**
The C_b increase under axial tension (H1.2) is optional and P_r varies along L_b; H1.3 (separate in-plane and out-of-plane checks) has an unclear scope.
- **Where:** H1.2, H1.3.
- **Now:** Neither is applied.
- **Change:** Ratios of beam-columns in tension or under mainly major-axis bending (lower with the options).

**Q34. Torsion in members that are not HSS (Section H3.3).**
H3.3 limits three stresses under torsion combined with the other forces: the normal stress (Eq. H3-7), the shear stress (Eq. H3-8) and a buckling stress "determined by analysis" (Eq. H3-9). The stresses are those of an elastic analysis of the cross-section (Commentary), so for an open section they include the warping normal and warping shear stresses. With the default analysis option the engine's members carry uniform (St. Venant) torsion only, and the Specification gives no expression for the buckling stress. It also gives no rule for neglecting a small torsional moment in such a member (the 20 % rule of H3.2 is for HSS). When may torsion in an I-shape or a built-up box be ignored, and how is it to be checked when it may not?
- **Where:** H3.3 and its Commentary (pp. 16.1-87, 16.1-416); `h_combined.py` (`_non_hss_torsion`); LIMITS.md 3.4; VERIFICATION.md 2 (tier F).
- **Now:** H3.1 and H3.2 are implemented for round and rectangular HSS (Q136 to Q142). For every other member torsion is outside the implemented scope and the output says so: engine rule, not AISC: the torsional moment is ignored only if the St. Venant shear stress estimate is ≤ 1 % of 0.6F_y (advisory record); otherwise `notChecked`, and the member is `incomplete`. Neither record can have tier F coverage, so the design results of a model in which a non-HSS member carries torsion are never a verified reference (Q126).
- **Change:** Three ways were seen: (a) warping torsion in the analysis and the stress analysis of H3.3 — Example H.6 of the Design Examples, the only one for a W-shape, takes its stresses from charts of AISC Design Guide 9, which was not opened; (b) a modelling decision in the generators that I-shaped members are released in torsion at their ends, so that they carry none; (c) a decision of the owner that the screening record does not count as a used check, which changes the tier F rule. The 1 % threshold itself stays an engine rule in every case but (a). **Way (a) was started:** the analysis now has warping torsion as an option (`analysis.torsion: "warping"`, off by default), and the design layer computes the elastic torsional stresses of an I-shape from it as quantities without a check. H3.3 itself is not implemented, and the records described under "Now" are unchanged with either torsion option; what an implementation needs from the owner is in Q143 to Q149.

**Q136. H3.2: is the 20 % threshold a property of the member or of each point along it?**
The first sentence of H3.2 compares "the required torsional strength, T_r" with 20 % of T_c without saying where; the second limits the interaction "at the point of consideration". Example H.5C of the Design Examples applies the threshold point by point: it evaluates Eq. H3-6 at the support and at the point where T_r = 0.2T_c, and leaves the rest of the beam, where T_r ≤ 0.2T_c, to the checks without torsion.
- **Where:** H3.2 (p. 16.1-86); Design Examples H.5C (H-23, H-24); `h_combined.py` (`torsion`, `_h3_interaction`).
- **Now:** Point by point, as the example. Eq. H3-6 is evaluated where T_r ≥ 0.2T_c — at the stations, at the points where T_r = 0.2T_c and at its maximum between stations (found numerically) — and the rest of the member is left to H1 and Chapters D to G. A member whose largest T_r does not exceed 0.2T_c gets the record "torsion neglected in the interaction".
- **Change:** With the member reading Eq. H3-6 would be evaluated along the whole member once its largest T_r exceeds the threshold. It is never smaller than the H1 value at the same point, so the reported interaction would rise (in Example H.5C from 0.333 to 0.69 at midspan, the value the flexure check gives there anyway).

**Q137. The torsional constant C of a round HSS: the User Note of H3.1 or the Commentary?**
The User Note says C "may be conservatively taken as" π(D − t)²t/2. Commentary Eq. C-H3-1 defines C as the polar moment of inertia divided by the radius, π(D⁴ − D_i⁴)/(32·D/2), and gives the User Note's expression as its approximation. The approximation is the LARGER of the two (1.7 % at D/t = 60, 4.6 % at D/t = 21.5, 9.8 % at D/t = 10), so it is not conservative. Example H.5B lists C = 7.95 in.³, which is the polar moment over the radius (7.948) and not the User Note value (8.317); with the latter its printed strength is missed by +4.4 %.
- **Where:** H3.1 User Note (p. 16.1-86); Commentary p. 16.1-414; `h_combined.py` (`hss_c_round`, `hss_c_round_user_note`); `tests/test_design_combined.py` (`test_design_example_h5b_is_not_reproduced_with_the_user_note_constant`).
- **Now:** The C listed in the shapes database is used for a named shape. Otherwise: round — the polar moment over the radius, cited as `Eq. C-H3-1`, with the User Note value shown in the details as not used; rectangular — the User Note formula (the same as Commentary Eq. C-H3-3), which reproduces Example H.5A within 0.3 %. The wall thickness in the file is the design wall thickness (Q18).
- **Change:** With the User Note value the torsional strength of every section of type `pipe` would be higher: by 3 % at D/t = 34 and by 12 % at D/t = 8, the range of the generated pipe sizes.

**Q138. Eq. H3-6 for a round HSS: which shear and which moments?**
H3.2 takes V_r/V_c as "the larger value for the x- or y-axis" and has one term each for M_rx and M_ry. A round section has no such axes.
- **Where:** H3.2; G5; F8; `h_combined.py` (`_h3_interaction`); Q21 and Q32 (the same choice in Chapter G and in H1).
- **Now:** The resultant shear force against the G5 strength and the resultant moment as one flexural term against the F8 strength, as in the engine's other checks of round sections. The resultant shear is not smaller than either component (up to 41 % larger); the single moment term is smaller than the sum of two terms (by up to 29 %).
- **Change:** The literal reading: the larger of the two shear components and the sum of the two moment ratios.

**Q139. Torsion of a built-up box section: H3.1 or H3.3?**
H3.1 and H3.2 are worded for HSS, which the Glossary defines as a section produced to one of the product specifications of A3.1a(b); H3.3 covers "non-HSS members". The Commentary says the critical stresses of H3.1(b) are those of G4 with k_v = 5, and G4 covers box sections as well as HSS.
- **Where:** H3.1, H3.3, Glossary; `design/section.py` (type `box` is a built-up box, never an HSS); `h_combined.py`.
- **Now:** A `box` is treated as a non-HSS member: its torsion is outside the implemented scope (Q34). A rectangular HSS exists in the engine only as a named shape of the shapes database.
- **Change:** With H3.1 and H3.2 applied to built-up boxes their torsion would be checked (with the User Note torsional constant, which assumes rounded corners, or with 2t times the mid-line area). In the 50 generated models examined no box carries a torsional moment, so no design reference would change.

**Q140. Eq. H3-2a: which length is "the length of the member"?**
The equation has L, "length of member", without reference to torsional restraints or to the part of the member that carries torsion.
- **Where:** H3.1(a); `h_combined.py` (`torsional_strength`).
- **Now:** The length of the design member (the chain of analysis members between its ends).
- **Change:** Only round sections whose Eq. H3-2b value is below 0.6F_y, i.e. D/t above (E/F_y)^(2/3) (69 for F_y = 345 MPa); none of the generated pipe sizes is that slender.

**Q141. Tier F evidence for Section H3.**
(a) `Sec. H3.2` (torsion neglected up to 20 % of T_c) is credited through the threshold moment 0.20T_c that Example H.5C prints (54.6 and 36.2 kip-in.), reproduced on the part of the beam that the example says is checked without torsion; the example prints no check of that part. (b) For a round HSS whose F_cr is the limit 0.6F_y the check cites Eq. H3-1 only; Eq. H3-2a and H3-2b are evaluated and shown but not cited, so Example H.5B (both above 0.6F_y) does not credit them and they stay partial, like Eq. H3-4 and H3-5. (c) Example H.5C is not reproduced end to end: the input format has no distributed torsional member load, so the test gives the engine the force diagrams of the beam (statics) and the section values the example prints. (d) For ASD the distance x to the point where T_r = 0.2T_c and the moment there are outside the 1 % policy (−1.6 %, −1.4 %): the example subtracts two torsional moments rounded to three figures. Quarantined as an expected failure; the interaction value at that point is inside the policy.
- **Where:** `tests/test_design_combined.py` (Examples H.5A to H.5C), `tests/test_design_endtoend.py` (H.5A, H.5B); `verify/design_coverage.json`.
- **Now:** As described; 6 of the 10 items of H3 are covered and none needs the shapes database.
- **Change:** If (a) is not accepted `Sec. H3.2` loses its coverage and an HSS with any torsion blocks a design reference. A distributed torsional load in the input format would allow (c) end to end.

**Q142. Eq. H3-6 without axial force and moment.**
The Commentary to H3.2 says that where normal effects are absent the square of (V_r/V_c + T_r/T_c) under-states the interaction and that the unsquared sum is the more accurate measure. The Specification text has the squared form only.
- **Where:** H3.2 and Commentary p. 16.1-416; `h_combined.py` (`_h3_interaction`).
- **Now:** The squared form as printed. Whether the limit of 1.0 is met is the same for both; the check adds a note with the unsquared sum when there is no axial force or moment at the governing point.
- **Change:** The reported utilisation only (0.64 instead of 0.80, for instance).

**Q35. Deflection checks.**
Chapter L gives no limits, combinations or reference lengths. Is deflection measured from the chord through the member ends; what is the reference for a cantilever; are combinations analysed with reduced stiffness admissible; is second-order analysis required?
- **Where:** L1, L2; `design/aisc360_22/serviceability.py`.
- **Now:** Limits and combinations are user input; deflection relative to the chord through the design-member ends, at stations only; members with a free end are `notChecked`; combinations with stiffness reduction are checked and flagged; no drift check.
- **Change:** Whether cantilevers can be checked; the meaning of every deflection ratio.

**Q36. Web classification under combined axial force and bending.**
Table B4.1a is for compression and B4.1b for flexure; nothing says which classifies the web of a beam-column.
- **Where:** B4.1.
- **Now:** B4.1a for the Chapter E checks, B4.1b for the Chapter F checks.
- **Change:** Capacities of beam-columns with webs between the two limits.

**Q37. Compression with intermediate brace points and a varying force.**
The Specification does not say how to infer unbraced lengths from an analysis model, nor which force pairs with which segment.
- **Where:** C3, E2.
- **Now:** L_c = K × the longest segment, with the largest compression anywhere in the member (conservative).
- **Change:** Compression ratios of braced columns with varying force.

**Q38. Elastic buckling stress from a buckling analysis.**
E3 permits F_e from an elastic buckling analysis instead of KL/r. Should reference solutions use it?
- **Where:** E3 (definition of F_e).
- **Now:** Not implemented; always Eq. E3-4 with the given K and L.
- **Change:** A link between the buckling analysis and the design module.

**Q39. Shapes that are not implemented.**
The reading notes list further ambiguities for channels (only F2 covers major-axis flexure; shear-centre loading), tees (F9 scope, stem depth), single and double angles (which leg in Table B4.1a, principal axes, how E4, E5 and E7 combine, H2 point checks), and unsymmetric shapes.
- **Where:** B4.1 Cases 3, 4; E4-3, E4-4, E5; F9–F12; G3; H2.
- **Now:** All such members are `notChecked` for compression, flexure and shear.
- **Change:** Only relevant if those shapes are to be implemented; each would need its own decisions.

**Q40. Sampling of demands.**
Shear, axial force and deflection are taken at result stations; `resultStations: 2` is allowed by the schema. Should the minimum be higher, or should a warning be given?
- **Where:** `design/demands.py`; schema `analysis.resultStations`.
- **Now:** Moments and the H1 interaction are evaluated between stations as well; with two stations the deflection check is `notChecked`; a shear extremum between stations (possible when a varying line load changes sign) is not captured.
- **Change:** Schema minimum (a format change), or a design warning.

**Q41. Demands without moment data.**
When the design module is called with forces that carry no moments (direct calls with numbers only), should flexure be skipped?
- **Where:** `design.check_member`.
- **Now:** No flexure or interaction check is produced and the member is `incomplete`, with a warning.
- **Change:** The contract of the Python interface only.

## B. Analysis formulation

Choices of the engine that no opened reference prescribes.

**Q42. Second order with shear deformation: Engesser or Haringx?**
The shear force that enters the shear strain of a compressed member can be defined normal to the deformed axis or normal to the rotated section. The two differ by terms of the order N/(G·A_s) times the shear deformation. AISC 360-22 does not prescribe one, and no opened reference decides.
- **Where:** THEORY.md 10.2; `solve/beamcolumn.py`; `oracle/beam.py`.
- **Now:** The engine uses the Engesser form (and requires N > −G·A_s). The oracle offers both and refuses to choose. No outside solver covers the case, so such results cannot be verified.
- **Change:** Second-order results with shear deformation, in the fourth digit or less for steel frames.

**Q43. Rigid links and diaphragms in second order.**
A rigid body that transmits forces while it rotates adds a rotational stiffness term (−Σ f·r at the master). The engine's constraint is the linear relation and leaves it out; for rigid end offsets the engine does include the analogous term. Should it be included for constraints?
- **Where:** THEORY.md 4, 16; CROSSCHECK.md 3.5.
- **Now:** Linear constraint, with a warning on the results. Measured difference between the two statements: 7.6 % in the largest displacement of one test model with leaning columns and torsion. Such combinations are not cross-checked (one eligible solver) and never served.
- **Change:** Second-order results of every model with constraints; they would become cross-checkable against the stiff-member emulation instead of against OpenSees.

**Q44. Rigid offsets not along the member axis in second order.**
Only the axial end force acts on the rotating arm (symmetric form); terms of the kind moment × rotation are neglected. Modelling the arm as a stiff member gives a different answer. Is this the intended convention?
- **Where:** THEORY.md 10.7.
- **Now:** As described; no outside solver has an error bound for offsets in second order, so the case cannot be verified.
- **Change:** Second-order results with transverse offsets.

**Q45. Sliding (transverse translational) releases in second order.**
The moment that the axial force produces across a sliding connection depends on how the connection is built.
- **Where:** `solve/nonlinear.py`, code `analysis.release-second-order`.
- **Now:** Refused for second-order and buckling analyses.
- **Change:** Needs a defined connection model.

**Q46. Own buckling of truss-type members.**
A truss-type member is a pin-ended strut with the I of its section in second-order and buckling analyses: compressed beyond its Euler load it refuses the analysis and it appears as buckling modes. Should member buckling of an axial-only member be left to Chapter E instead? This matters for `compressionOnly` members used as contact elements and for placeholder sections.
- **Where:** THEORY.md 10.6; refusal `stability.beyond-critical-load`.
- **Now:** Refused, with a message naming the member and its Euler load.
- **Change:** Whether braced frames with slender compression diagonals can be analysed in second order; Ziemian frame 7 "Right"; MGZ Example 9.1.

**Q47. Diaphragm with slaves outside the master's plane.**
The diaphragm rule uses the in-plane part of the offset only, which is not a rigid-body constraint when a slave is off the plane and then violates global moment equilibrium. Should validation refuse it, or should the constraint use the full offset?
- **Where:** THEORY.md 4; code `constraint.diaphragm-out-of-plane` (warning).
- **Now:** Accepted with a warning; the solver refuses the result when its moment check fails.
- **Change:** Either an earlier, clearer refusal or a different constraint.

**Q48. Default conditioning threshold.**
`pivotTolerance` 10⁻¹⁰ refuses stable models with stiffness contrasts of about 10⁸ as "ill-conditioned", and two almost-free release springs at one member as a member mechanism.
- **Where:** THEORY.md 6, 7; `defaults.py`.
- **Now:** As stated; the user can change the tolerance.
- **Change:** Which stiff-member models run; verification substitutes already use 10⁻¹⁵.

**Q49. Unused nodes and rotations of truss-only nodes.**
They are removed from the solution, reported as zero and listed in a warning. Should a benchmark model with an unused node be refused instead?
- **Where:** THEORY.md 6.
- **Now:** Removed with a warning; a load on such a degree of freedom is refused as a mechanism (causes `no-stiffness` / `only-truss-members`).
- **Change:** Validation of generated and submitted models.

**Q50. A loaded node without members.**
Is it a validation error with its own code, or a mechanism?
- **Where:** `solve/stability.py`; VERIFICATION.md 4.
- **Now:** A mechanism of kind "node", cause `no-stiffness`. An earlier build of the diagnosis tiers could not confirm it (12 attempts quarantined, the two curve balls that produce it never served). The tiers now keep loaded degrees of freedom, and in the dataset in `data/` both curve balls, `constraint_removed` and `constraint_wrong_master`, have tasks.
- **Change:** Whether `constraint_removed` and `constraint_wrong_master` can be served.

**Q51. Mechanisms that are neither rigid-body nor single-node.**
Three hinges in line or a pin-jointed portal are reported as one "distributed" entry with a count and node participations, because no canonical basis exists. Is that enough as a reference answer?
- **Where:** THEORY.md 7.
- **Now:** As described; the verification compares the count and the participating nodes only.
- **Change:** Scoring of mechanism diagnoses.

**Q52. Refused combinations.**
A refused combination is delivered as an exception carrying the other combinations. Should the results document hold an explicit record of the refusal?
- **Where:** `solve/analysis.py`; results format.
- **Now:** Exception (strict) or omission with a `NO RESULTS` warning.
- **Change:** The results format (an addition).

**Q53. Buckling factor quoted in a "beyond critical load" refusal.**
It is obtained by bisection on scaled axial forces, not from the linear buckling analysis; the two agreed to better than 0.2 % where compared.
- **Where:** `solve/nonlinear.py`.
- **Now:** The message gives the value as approximate and states the basis it uses.
- **Change:** Wording only.

**Q54. Station shear in second order.**
Reported shears are components along the undeformed axes. Should the results also carry the shear normal to the deformed axis for the Chapter G checks and the moment interpolation?
- **Where:** THEORY.md 10.8; `design/demands.py`.
- **Now:** Only the undeformed-axis components; the design module uses them as they are.
- **Change:** Shear ratios and between-station moments in second order (small).

**Q55. A station-level statics check inside the engine.**
The engine's invariants close at the member ends; a wrong interior station value passes them. The verification layer now recomputes every station (tier D). Should the engine do so on every solve?
- **Where:** THEORY.md 8, 17; `verify/stations.py`.
- **Now:** Only in tier D.
- **Change:** Protection of ordinary runs outside the verification pipeline.

**Q56. Overlapping rigid offsets.**
Offsets that reverse the flexible length are accepted silently; local x flips.
- **Where:** THEORY.md 17.
- **Now:** Accepted; results are consistent with the independent reference.
- **Change:** A warning or a refusal.

**Q57. Subdivision tolerance tied to the iteration tolerance.**
With an axial force varying along members, the comparison between subdivision levels has a round-off floor near 10⁻⁹, so tighter `convergenceTolerance` values end as "not converged".
- **Where:** THEORY.md 10.4, 17.
- **Now:** As described; verification models use 10⁻⁹ at the tightest.
- **Change:** Usable range of the tolerance.

**Q58. A slack one-sided member with its own loads.**
It carries its loads to its ends as a simply supported beam in first order, including a small axial part, with no second-order effect on that member.
- **Where:** THEORY.md 13.
- **Now:** As described.
- **Change:** Results of braced frames with self weight on tension-only braces (small).

**Q59. Tension-only members with second-order analysis.**
A braced frame with a linear buckling factor of 7.65 was refused at its own loads as beyond critical (reported factor about 0.38) when its strength combination was switched to second order. Intended or a defect?
- **Where:** `solve/nonlinear.py`; `examples/05_braced_frame.json`.
- **Now:** The present code analyses that case, with three slack braces (`tests/test_solve_roundoff_scales.py`). The generators still never combine the two (`bench/families/braced_frame.py` switches second order off when tension-only bracing is drawn).
- **Change:** Whether generated braced frames may use second order with tension-only bracing.

**Q60. States in which all forces vanish.**
A rigid-body response to a support settlement gives forces that are rounding errors; ratios of two rounding errors made the engine refuse a valid solution and made the superposition check quarantine correct models.
- **Where:** THEORY.md 8.1, 8.2.
- **Now:** A round-off floor on the force scales has since been added to the invariants and to the superposition check; the settlement frame now runs (`tests/test_solve_roundoff_scales.py`). The station checks of tier D have their own floor.
- **Change:** Confirm the floor (16 machine epsilons × the stiffness-times-displacement scale) as policy.

**Q61. Several mechanisms with idle one-sided members.**
The uniqueness test of the active set decides only the case of one mechanism.
- **Where:** THEORY.md 13.
- **Now:** Several mechanisms with idle members are refused.
- **Change:** Some valid braced models are refused.

**Q62. Section properties from dimensions against tabulated values.**
Thin-wall J and C_w, simple shear areas and sharp box corners differ from tabulated properties. Which is the reference for a named shape?
- **Where:** `sections.py`.
- **Now:** Computed values unless `overrides` or a database shape gives others; the approximations are listed in the output.
- **Change:** Agreement with published examples that use tabulated properties.

## C. Verification policy

Rules of the verification pipeline that decide what may be called verified.

**Q63. Tier C in second order: how is the error of the outside solvers bounded?**
Both outside solvers discretise the beam-column problem, so the comparison must allow for their error. The first rule used a leading-order (Richardson) estimate, which equals the error itself when the engine is exact; correct models then missed by under 1 % to a factor 2, and most second-order models were quarantined (261 attempts in the dataset build, 10 AISC and vendor problems). Options were: keep it; a stated safety factor; compare with the extrapolated result; a different estimate.
- **Where:** VERIFICATION.md 2 (tier C); CROSSCHECK.md 1.3, 3.4; `crosscheck/runner.py`; `verify/policy.py`.
- **Now:** Replaced, while this file was written, by a bound from three refinement levels of each outside solver (the last level-to-level difference, enlarged when the contraction is poor; no estimate when the levels do not contract); `estimateSafety` stays 1.0; the translators were corrected for a first-order term. A verified second-order record now means agreement within the bounds of the two outside solvers; for OpenSees the bound is about three times its discretisation error (acceptance table of CROSSCHECK.md 1.3). The dataset in `data/` was built with this rule. One attempt of that build shows the bound of PyNite too small by a factor 1.4 on an extreme model (`data/QUARANTINE_NOTES.md`, case 1); it was quarantined.
- **Change:** The owner should confirm the new rule, or choose another. It decides whether second-order references exist at all, and how loose "verified" is for them (10⁻⁵ to 10⁻³).

**Q64. Printed precision against hand-rounded textbook values.**
The one tolerance for a published target is half a unit of its last printed digit. Hand calculations in a textbook carry three or four digits in their working, so their last printed digit is often unreliable. Is a written, source-level rule wanted for such sources (for example a tolerance from the digits carried in the working)?
- **Where:** VERIFICATION.md 5; `verification/problems/mgz/`.
- **Now:** No tolerance was changed: 18 problems of McGuire/Gallagher/Ziemian are quarantined only for this reason (differences 6·10⁻⁵ to 6·10⁻³; the engine agrees with the exact solution of the book's own equations).
- **Change:** Up to 18 problems would become active.

**Q65. Precision of listed inputs.**
The Ziemian data set lists coordinates and loads to five significant figures but displays moments to 0.01 kip·in. Should the tolerance of a target account for the precision of the inputs?
- **Where:** VERIFICATION.md 5; `verification/problems/ziemian/`.
- **Now:** It does not: five first-order moment problems that differ by at most 2.6·10⁻⁵ are quarantined.
- **Change:** Those five problems.

**Q66. "Printed precision" of a spreadsheet.**
The data set stores doubles and displays three or two decimals. Is the displayed number the printed value?
- **Where:** `verification/problems/ziemian/README.md`.
- **Now:** Yes: the target is the number as displayed, the stored value is recorded in the note. With the stored doubles and the floor 10⁻⁶ nearly all first-order targets would be quarantined too.
- **Change:** The status of the 14 active Ziemian problems.

**Q67. Tier F: what must be covered, and at what granularity?**
(a) Should classification cases and advisory checks (slenderness, torsion screening) block a design reference? (b) Should a `notChecked` item with zero demand block, or only limit states with a demand ("used" = utilisation above 10⁻⁹, as implemented)? (c) A reproduced strength credits every clause item of its check, including classification cases reached with ratios the test invented. (d) Side (a) is recognised by a test naming convention. (e) Is coverage per equation the right unit, or per limit state and shape?
- **Where:** VERIFICATION.md 2 (tier F), 7; `verify/tier_f.py`; `tools/build_design_coverage.py`.
- **Now:** As in (b) and (c); 71 of the 90 items of the registry are fully covered; not fully covered are E4-1/E4-2, E7-7, F3-2, F6-3, F6-4, F7-5, F7-6, F8-2 to F8-4, G2-10, G2-11, H3-2a, H3-2b, H3-4, H3-5, Table B4.1a Case 8 and Table B4.1b Case 21. The torsion screening record of a member that is not an HSS (an engine rule, with a nonzero value) blocks, as every used check does; it is not credited (see Q34, Q126). Sections L1/L2 (deflection limits) are covered.
- **Change:** Whether most generated models can have a verified design reference. With Eq. F2-7 and Section F3.1 covered, models whose only gap was one of those now can (VERIFICATION.md 2). The committed dataset was rebuilt on this registry: it holds 134 design tasks and 434 tasks that use design results, all on continuous beams, portal frames, plane multi-storey frames, braced frames and a few stair frames; 84 attempts and the design task of 130 verified cells remain blocked by tier F (data card, "Quarantine log").

**Q68. How are the tier-F gaps to be closed?**
Several limit states have no Design Example that prints a comparable strength (torsional buckling strength, slender flanges, box cases, round local buckling). Is a hand calculation alone enough for those, or must an opened source supply printed values?
- **Where:** `verify/design_coverage.json`; REFERENCES.md 2.1 (Manual) and R13 (Shapes Database).
- **Now:** Both kinds are required; such items stay uncovered.
- **Change:** The same as the previous question.

**Q69. Problems recomputed from a published statement: tier A or tier B?**
For the vendor problems and five textbook problems the targets are computed in this repository; only the statement is published. They are labelled tier B with their own basis.
- **Where:** VERIFICATION.md 2 (tier B); `verification/problems/staad/`, `ansys/`, five in `mgz/`.
- **Now:** Tier B, basis `recomputed-from-published-statement`, counted separately in the report; the documents say they are evidence of the same kind as tier A.
- **Change:** Relabelling 30 problems to tier A; the headline count of "published problems reproduced".

**Q70. The AISC Commentary problems: what they count for.**
The Commentary names its benchmark member (W14x48) and gives no section property. The 32 problems now name the shape and take A and I_x from the user's AISC Shapes Database at run time; nothing is calibrated on the Commentary's own values any more, and all 64 targets are within the Commentary's tolerance (largest differences 0.24 % on a moment, 0.40 % on a deflection). Two things remain for the owner: (a) the 16 with-shear problems are met by the same model without shear deformation, because the Commentary's tolerance (3 % and 5 %) is wider than the whole shear effect — do they count? (b) the problems are *not run* without the database (Q127), so a user without it sees 32 fewer problems.
- **Where:** `verification/problems/aisc-commentary/README.md`.
- **Now:** Counted as active tier-B problems when the database is present; each with-shear problem states that it does not test shear deformation. Without the database: not run, neither passed nor failed.
- **Change:** (a) 16 problems. (b) see Q127.

**Q71. Should the tableau solver be a required tier?**
It is the only solver that reads the raw input file itself; every other route takes the model as resolved by `benchfea.model`. It is by the same author as the engine.
- **Where:** VERIFICATION.md 2 (extra evidence); `tests/independent/tableau.py`; LIMITS.md 4.5.
- **Now:** Extra evidence only (`--extra-evidence`); never changes a status. The dataset audit ran it on all 166 stable models (largest difference 5.6·10⁻¹²).
- **Change:** Protection against an input-interpretation error common to all routes; cost per verification; it lives under `tests/`, not in the package.

**Q72. Buckling factors have no second independent solver.**
Neither translator computes buckling. May buckling references be published on tier A, D and E only, or should an eigenvalue route through OpenSees tangent matrices be added?
- **Where:** CROSSCHECK.md 4; VERIFICATION.md 7.
- **Now:** A model with buckling results can never pass tier C; no buckling factor is served.
- **Change:** Whether buckling tasks can exist.

**Q73. Features that only one outside solver represents.**
Shear deformation and partial axial/shear/torsion releases have one eligible solver (or none). Is one outside solver plus the in-repository oracle acceptable for them, or must a third solver be obtained?
- **Where:** CROSSCHECK.md 4, 5.
- **Now:** Not cross-checked, not publishable as verified.
- **Change:** Whether such models can be served.

**Q74. Slack members that carry member loads, in tier C.**
The outside solvers get the linear model of the engine's active set; loads on removed slack members must reach the nodes by the engine's rule.
- **Where:** VERIFICATION.md 2 (tier C substitutions).
- **Now:** When the examples were written this case was refused by tier C; the loads of slack members are now computed from the load definitions and passed as nodal loads (`tests/test_crosscheck_estimate.py`).
- **Change:** Whether tension-only models with self weight can be verified; confirm the lumping rule as part of the contract.

**Q75. Tolerance of the superposition and reciprocity checks.**
10⁻⁹ was missed at about 1.6·10⁻⁹ by one first-order model. Is the tolerance meant to be that tight?
- **Where:** `verify/policy.py` (tier D).
- **Now:** The tolerance is unchanged (10⁻⁹). The build of the dataset in `data/` logs no attempt that misses it.
- **Change:** A handful of quarantines.

**Q76. Design Examples: rounded chains and internal inconsistencies.**
Printed strengths come from chains of three-figure intermediates, from table look-ups, and are occasionally inconsistent (a printed 155 against 258/1.67 = 154.5; a printed 598 from an interpolated table against 594 from the equation). Match the printed value with a tolerance, or replicate the rounding?
- **Where:** `tests/design_examples/`.
- **Now:** One tolerance, 1 % on a printed value, never tuned per case; where the print is inconsistent the test asserts the equation's value and records the discrepancy. Largest deviation 0.95 %.
- **Change:** Nothing unless the tolerance is tightened.

**Q77. Design Examples that do not list their inputs.**
Several examples assert compactness or take strengths and lengths from Manual tables without listing the section properties. The tests supply stated placeholders or take the tabulated value as input.
- **Where:** `tests/test_design_*.py`, `tests/test_design_review.py`.
- **Now:** Such cases are partial reproductions and are marked so; a placeholder is never taken from memory. They still give tier-F credit to the check whose strength is reproduced.
- **Change:** Tier-F credit of a few items; resolved by the Manual or the Shapes Database.

**Q78. Mechanism diagnoses that cannot be verified.**
A mechanism through slack one-sided members, a "distributed" mode (counted, not tested as a vector) and an ill-conditioned classification near the tolerance.
- **Where:** VERIFICATION.md 4.
- **Now:** Slack mechanisms are always quarantined; the others are verified by count and participation only, or fail tier N.
- **Change:** Which mechanism tasks can be served.

**Q79. Quarantine is per problem, not per target.**
One missed target quarantines the whole problem, which is why vendor-printed values and load levels were split into separate problems.
- **Where:** `verify/problems.py`.
- **Now:** Per problem.
- **Change:** The number and naming of problems.

**Q80. Problems that need a transformed comparison.**
An inclined roller is modelled in rotated axes; values the source prints in other axes would need a propagated tolerance.
- **Where:** `verification/problems/mgz/` (Example 13.5).
- **Now:** Only the directly comparable value is a target.
- **Change:** Two further targets.

**Q81. Scope of a tolerance stated by the source.**
The Commentary's 3 % / 5 % is applied to all its tabulated values (with and without shear, US and SI tables). Is that the intended scope?
- **Where:** VERIFICATION.md 5, rule 2.
- **Now:** Applied to all 64 values; actual differences are at most 0.38 % and 0.88 %.
- **Change:** Nothing at the present differences.

## D. Published sources

Questions the opened sources leave open. Until answered, the affected problems are quarantined or excluded.

**Q82. AISC Commentary C2.1: section properties and method of the benchmark solution.**
Which I_x, area, shear area and shear modulus were used for the benchmark member; is the reference solution closed form or computed, and with which shear formulation? The support idealisation of Case 1 is read from a sketch.
- **Where:** Commentary C2.1, p. 16.1-337.
- **Now:** A and I_x: the listed values of the AISC Shapes Database v16.0 for the named shape (they give the Commentary's zero-axial-load values within 0.22 %). Shear area: not in the database and not stated; the engine's labelled A_sy = d·t_w is used for the with-shear problems. G: the Specification's 11,200 ksi (77 200 MPa), which the Commentary does not state for this problem.
- **Change:** Nothing measurable at the Commentary's tolerance; the with-shear deflections move by a few tenths of a percent with another shear area.

**Q83. AISC Design Examples C.1A–C: the analysis model behind the figures.**
Does the software behind the figures include shear deformation, and with which shear areas and shear modulus; were its loads the rounded numbers of the figure; why is its second-order amplification smaller than the engine's; how are the leaning column and its link modelled? The examples say only "analysis software that accounts for both P-Δ and P-δ effects"; their text and figures hold no statement on shear deformation, shear areas or G.
- **Where:** Design Examples v16.0, pp. C-2 to C-17; `verification/problems/aisc-de/README.md`, `quarantine.py`, `diagnosis_shear.py`.
- **Now:** The project owner decided to accept shear deformation in these frames. It is a modelling assumption, accepted because it reproduces the first-order results; the source does not state it, and the problems are therefore no independent confirmation of the engine's shear deformation or of its shear-area definition. Every problem carries it in `ownerAcceptedAssumptions`, which `benchfea verify` and the verification report print with the outcome. Entered: A_sy = d·t_w (the engine's labelled definition; the database lists no shear area) and G = 11,200 ksi (AISC 360-22 Section E4), times 0.8 in Example C.1A like E (Section C2.3(a)). Result at the unchanged tolerance (half a unit of the last printed digit): five first-order problems reproduce all their targets and are active; `c1b-first-order-asd` misses its drift by 1.02 times the tolerance (0.154489 in against the printed 0.155 in) and is quarantined; the four second-order problems miss 2 to 5 of 7 targets (drift 2.5–3.9 % too large) and are quarantined, cause not established.
- **Open, not decided by the result:** (a) G = 11,200 ksi as the Specification states, or E / 2.6 = 11,154 ksi (Poisson's ratio 0.3)? With E / 2.6 the missed first-order target passes (1.00 times the tolerance). (b) The ASD loads of C.1A and C.1B as the figure prints them (0.614 kip, 154 kips) or unrounded (0.6144 kip, 153.6 kips)? With the unrounded loads the same target passes too. All 42 first-order numbers are reproduced only for a shear stiffness between 0.9915 and 0.9962 times the one entered. (c) Second order: three of the four printed sets of base shears are not in horizontal equilibrium with the printed drift on the displaced frame (short by 0.004 to 0.008 kip, a check of the source's own numbers), and a P-Δ iteration stopped after 3 steps (C.1A) or 2 steps (C.1B) would give the printed drifts — a conjecture; the same estimate does not reproduce the other targets. Were the printed second-order results taken from an iteration that had not converged?
- **Change:** (a) or (b) answered one way: `c1b-first-order-asd` becomes active. (c): the four second-order problems could be rebuilt or dropped as targets; until then they stay quarantined.

**Q84. Ziemian frame 3: first-order mismatch.**
First-order displacements differ by up to 1.4·10⁻³ with alternating sign between column lines, although the critical load ratio reproduces to 6.5·10⁻⁶. Are the loads of the published runs the ones listed?
- **Where:** `verification/problems/ziemian/`.
- **Now:** Both first-order displacement problems of frame 3 quarantined; cause not identified.
- **Change:** Two problems; confidence in the frame-3 model.

**Q85. Ziemian: member numbering.**
The data set numbers members without defining the numbering; for frames 3, 5 and 7 it lists fewer members than there are member lines.
- **Where:** Results spreadsheet.
- **Now:** Inferred for frames 1, 2 and 9 from first-order moments and plastic moments (so the first-order moment targets are not independent evidence of the mapping); no moment targets for frames 3, 5, 7.
- **Change:** Moment targets for three more frames.

**Q86. Ziemian frame 1: unrounded loads.**
All first-order results are below the engine's by the same factor 1 − 1.73·10⁻⁶.
- **Where:** Model spreadsheet.
- **Now:** Within tolerance for displacements; contributes to the quarantined moment problems.
- **Change:** The moment problems of frame 1.

**Q87. Ziemian: comparing with the second-order (work-control) results.**
The data set's analysis is a large-displacement analysis; the engine's is small-displacement. The two theories differ by 0.4–2.7 % on these frames, and a corotational analysis still differs from the data set by 0.1–0.7 %, which is unresolved. Is there a tolerance the authors consider appropriate, and should the engine's theory be accepted as it is?
- **Where:** `verification/derive/ziemian_diagnosis.py`.
- **Now:** All 12 second-order problems quarantined as a difference of theory.
- **Change:** Twelve problems; whether a large-displacement option is wanted in the engine.

**Q88. Ziemian: critical load ratios of frames 1 and 7.**
The engine is lower by 9.5·10⁻⁵ and 6.1·10⁻⁵, which crosses the third displayed decimal; the data set's own discretisation (four cubic elements) reproduces its values.
- **Where:** Summary tab.
- **Now:** Two problems quarantined: the source value is a discretised approximation.
- **Change:** Two problems, under a rule for discretised source values.

**Q89. McGuire/Gallagher/Ziemian Example 4.15: which input?**
The support area is printed as an expression and as its rounded value; with the expression the printed results are met, with the rounded value they miss in the last digit.
- **Where:** Example 4.15.
- **Now:** Quarantined rather than choosing the reading that passes.
- **Change:** One problem.

**Q90. Examples 9.5 and 9.6: second-order moments.**
The book's incremental scheme, step size and geometry update are not stated; its values are 3–6 % below the equilibrium solution of its own element matrices. A label "1660" on the moment diagram of Example 9.6 is not identified.
- **Where:** Examples 9.5, 9.6.
- **Now:** Two problems quarantined; the label is not used.
- **Change:** Two problems.

**Q91. Source values computed with a stated discretisation.**
Examples 9.5 and 9.8 print critical loads from a few elements with an approximate geometric stiffness (0.3 % and 0.8 % above the exact value). Is a rule wanted for such targets?
- **Where:** Examples 9.5, 9.8.
- **Now:** Quarantined: "discretised approximation, no stated error bound". Where the book also prints the theoretical value, that is the target.
- **Change:** Two problems (and the two Ziemian ones above).

**Q92. Suspected misprints and ambiguities in the book.**
Example 4.12 (a reaction printed 0.423 against 0.413 in its own figure), Example 13.2 (a rotation 2.9 % off its own equations), Example 9.3 (a coefficient printed two ways), Example 13.3 (sense of joint moments drawn as arrows), the sign in the general statement of Eq. 13.29, Example 5.3 / 5.7 (one coefficient printed two ways).
- **Where:** As named.
- **Now:** Affected problems quarantined with the evidence; where a reading was needed it is stated in the problem.
- **Change:** Up to four problems.

**Q93. Examples excluded for missing data.**
Example 9.7 (support type only in a small figure), 9.13 and 13.9 (section properties not printed), 9.14 (coordinates not printed). Chapter 6 was not reviewed.
- **Where:** As named.
- **Now:** Excluded; listed in the README.
- **Change:** Further problems, with a shapes table or the missing data.

**Q94. STAAD 3D frame: local-axis convention.**
The page's largest moments about local y and z depend on the vendor's convention for an inclined member, which the page does not state.
- **Where:** STAAD.Pro Help, "3D Frame Max Forces".
- **Now:** Only the largest axial force is a target.
- **Change:** Two more targets.

**Q95. Vendor pages whose sketches could not be read.**
Supports and load positions of some pages are given only in a sketch. VM217's fixed bases are deduced from the page's two formulas; VM21's supports and VM4's load direction rest on the text. Where a page's text and input listing disagree, the listing is followed.
- **Where:** `verification/problems/staad/`, `ansys/`.
- **Now:** Used only where text or listing fix the problem; each reading is written in the problem's analysis text.
- **Change:** Confirmation of two statements; further pages.

**Q96. Design Examples: errata status and numbering.**
No revision date is printed beyond "Version 16.0"; one example cites an equation of F7 under a different number than the Specification prints.
- **Where:** Front matter; Example H.5C.
- **Now:** The Specification's numbering is cited.
- **Change:** Nothing unless an erratum changes a printed value.

**Q97. AISC Shapes Database: what the file leaves open.**
The database (v16.0) was supplied by the project owner and has been read; column names, the two unit blocks and the units are no longer assumptions (SHAPES_DATABASE.md). What the file itself leaves open: (a) **Terms.** The `Readme` sheet has a disclaimer and no statement on copying; the terms under which AISC distributes the file were not seen. (b) **Identity.** The supplied copy was last saved in October 2026 according to its own properties; whether it is the file AISC distributes is unknown. (c) **h/t_w of M, S and HP shapes.** The listed ratio is (d − 2·k_des)/t_w within rounding for every W-shape but not for most M, S and HP shapes; the `Readme` sheet does not say how it is built. (d) **D/t.** The `Readme` sheet's note on this column names the inside diameter; the listed numbers are (outside diameter)/t_des within rounding on nearly all rows and never (inside diameter)/t_des. (e) **Pipes and a few radii of gyration.** Some listed values disagree with a formula of other listed values by more than rounding (pipes: radius of gyration, section modulus, design thickness; I-shapes: a few radii). (f) **Shapes with sloped flanges** (the M-shapes the file marks, and possibly S-shapes, about which the file says nothing) are checked as I-shapes with the listed properties; AISC 360-22 gives no separate rule that this project has read. (g) **Single angles** are refused because the listed inertias are about the geometric axes; **double angles** because no J is listed.
- **Where:** `shapes.py`; `design/section.py`; SHAPES_DATABASE.md 1, 5, 6; `verification/shapes_database_evidence.json`.
- **Now:** (a) not redistributed; each user obtains the file. (b) the SHA-256 of the copy read is stored; tests that compare with stored counts are skipped for another copy. (c), (d), (e) the listed value is used as listed, with the database named as its source; the rows outside rounding are counted in the stored summary, not hidden. (f) checked as I-shapes. (g) refused with the reason.
- **Change:** (a) whether the file, or values from it, may ever be distributed with the project. (c) web classification and shear of M, S, HP shapes by up to the difference shown in SHAPES_DATABASE.md 6. (d), (e) wall classification and slenderness of a few pipes. (f) whether M and S shapes should be design-checked at all. (g) whether angles become available by name.

**Q98. Parts of opened sources not yet used.**
STAAD: about nine pages not transcribed (one with 28 end moments of a hand method); ANSYS: the remaining pages; Design Examples: E.5–E.8, E.13, E.14, F.10–F.13 read from the index only.
- **Where:** READMEs under `verification/problems/`.
- **Now:** Listed as not examined.
- **Change:** More problems and tier-F coverage.

**Q127. Verification problems that name a shape: values in the repository, or the database at run time?**
A published problem that names an AISC shape and prints no properties needs a handful of listed values (two to four numbers per shape). The terms of the Shapes Database were not seen (Q97 a), so no value is committed: such a problem holds `model.template.json`, an input file that names the shape, the engine completes it from the user's database when the problem is run, and without the database the problem is reported as *not run* — neither passed nor failed. May the few values of a named shape be committed as the problem's data instead? A second question, raised by the Design Examples frame and by one re-examined vendor page together: the printed first-order results of the Design Examples' software and the vendor program's printed result agree with shear deformation at A_sy = d·t_w, and neither source says so — may that be taken as the model of such a source? For the Design Examples frame the owner has answered: shear deformation is accepted there as a labelled assumption (Q83). The vendor page is not covered by that decision.
- **Where:** `verify/problems.py` (`model.template.json`, outcome `not-run`); `verification/problems/aisc-commentary/`, `aisc-de/`; `verification/problems/staad/README.md` ("re-examined with the shapes database").
- **Now:** 42 problems need the database at run time (32 Commentary, 10 Design Examples). The Design Examples frame includes shear deformation as an owner-accepted assumption (Q83). The two STAAD pages that name AISC shapes stay excluded: shear deformation and shear areas are not stated on the pages and decide the result at the printed precision. A program's own results are never targets.
- **Change:** With values committed, the 42 problems would run for every user and in continuous integration. With the shear-area reading accepted for the vendor page as well, possibly one STAAD page could be added.

## E. Benchmark design

Policy choices of the task set, the scoring and the split.

**Q99. Design-only curve balls and tier F.**
A design-variable curve ball changes no analysis result. Its *diagnose* answer is the change record, not a design value. May it be served when only the analysis tiers pass?
- **Where:** BENCHMARK.md 1, 9; `bench/tasks.py`.
- **Now:** No: the reference is verified in design mode, tier F is not covered, and all five `design_*` curve balls are never served.
- **Change:** Five curve balls enter the dataset.

**Q100. Second order in generated models.**
Second order is drawn by default at levels 3–5, and with the earlier tier-C rule nearly all such models were quarantined. Should it be default-off until Q63 is settled?
- **Where:** `bench/generate.py`; DIFFICULTY.md.
- **Now:** Default on. With the present tier-C rule (Q63) 342 of the 962 tasks of the dataset in `data/` are on second-order models.
- **Change:** Composition of the dataset.

**Q101. Base models shared between train and held-out.**
In the stored dataset 12 held-out instances (34 tasks) use base models that train tasks also use; for 10 repair tasks the reference answer is also a train reference answer.
- **Where:** BENCHMARK.md 7; `bench/splits.py`.
- **Now:** The generator seed now carries the split, and the held-out pairs are chosen by a rule on names only; the dataset in `data/` was rebuilt with this rule, and its audit finds no base model and no curve-balled model in both splits (`data/CHECKS.json`).
- **Change:** Nothing further if the owner accepts the rule. Another rule means a rebuild (hours on four cores) and refreshed numbers.

**Q102. `invalid-model` curve balls.**
A curve ball that makes the model invalid has no analysis to verify. Should a diagnose task against the validator's problem list be served?
- **Where:** BENCHMARK.md 9.
- **Now:** Never served.
- **Change:** One curve ball (`constraint_wrong_slave`) in generated families.

**Q103. Curve balls whose reference cannot be verified.**
`constraint_removed`, `constraint_wrong_master` and `offset_sign_reversed` produce models whose reference is quarantined by construction. Keep them applicable with that recorded, or refuse them by default?
- **Where:** CURVEBALLS.md.
- **Now:** Applicable; the record says the reference is not expected to verify; with verification required they are refused.
- **Change:** Three curve balls.

**Q104. What counts as a change that matters?**
Is a change of a design ratio alone material? It is counted only for curve balls that change a member's resistance; for demand-only curve balls an analysis change of at least 5 % (or a pass/fail flip) is required.
- **Where:** CURVEBALLS.md; `bench/curveballs/measure.py`.
- **Now:** As described; thresholds are the same for every model.
- **Change:** Applicability of several curve balls.

**Q105. Should verification be the default when applying a curve ball?**
It is rigorous but takes seconds to minutes per candidate.
- **Where:** `bench/curveballs` (`apply(verify=)`).
- **Now:** Off by default in `apply`; always on in the dataset builder.
- **Change:** Convenience against the risk of an unverified reference outside the builder.

**Q106. Scoring rules introduced by the implementation.**
(a) A mechanism claimed for a stable model halves the diagnose score. (b) A correct repair that the pipeline cannot verify scores 0. (c) Tolerances: predict 1 % full / 5 % zero with tools, 5 % / 25 % without; repair 2 % / 10 %. (d) Diagnose weights. (e) Only quantities moved by at least 15 % are asked for in a repair; since design results became verified references the same rule applies to the design ratio of a repair, and a design-only change that moves no governing ratio by 15 % has no repair task (7 cells of the committed dataset).
- **Where:** BENCHMARK.md 4; `bench/scoring.py`.
- **Now:** As listed.
- **Change:** Scores; none of the references.

**Q107. Licence.**
Under which licence are the code and the generated dataset published? The Ziemian-derived problem files carry CC BY 4.0 obligations whatever the answer.
- **Where:** `LICENSE`; `pyproject.toml`; `data/DATA_CARD.md`; README.md "Licence"; REFERENCES.md R4.
- **Now:** A `LICENSE` file with the MIT licence ("BenchmarkFEA contributors") was added when the repository was prepared for publication, and `pyproject.toml`, the README and the data card name it. No decision of the owner on the licence is recorded in the project notes, so the file stands until the owner confirms or replaces it.
- **Change:** Whether, and on which terms, anyone else may use the engine and the benchmark. Another licence means replacing the file and the four places that name it.

**Q108. Dataset in the repository.**
34 MB of JSON in 2888 files, built from seeds 0 and 4 only, so each train pair has one seed. Keep it in the repository, compact it, or build more seeds (hours each on four cores: the search for the reference design of a design task on a large second-order frame takes many minutes)?
- **Where:** `data/`.
- **Now:** As built.
- **Change:** Repository size; statistical weight of scores.

**Q109. Features never drawn by default.**
Buckling requests, tension-only bracing and second order with diaphragms are opt-in because they cannot pass tier C; default models therefore contain none.
- **Where:** DIFFICULTY.md.
- **Now:** Opt-in.
- **Change:** Coverage of those features by the benchmark.

**Q110. Generator acceptance thresholds.**
Buckling factor at least 2, sway amplification at most 1.5, half the members with ratio 0.3–1.1, generic section catalogue, loads not from a loading code.
- **Where:** DIFFICULTY.md 3, 5.
- **Now:** As listed, never relaxed per family.
- **Change:** What the models look like.

**Q111. Generator defects found by downstream users.**
Three seeds of one family raised an invalid-model error (an empty design group) instead of rejecting the draw; generated documents shared one object between a member's two end releases.
- **Where:** `bench/families/`.
- **Now:** An earlier dataset build logged 24 attempts as `generator-error`. The build of the dataset in `data/` logs none.
- **Change:** A rebuild changes which base models are used.

**Q112. Numbers in the documents after a rebuild.**
The dataset tables of BENCHMARK.md and the data card are generated (`tools/build_dataset_docs.py`, with a `--check` that the test suite runs). Numbers of the dataset quoted in other documents (LIMITS.md 4.3 and 5, REQUIREMENTS_TRACE.md, this file) are still written by hand.
- **Where:** BENCHMARK.md 8; LIMITS.md 5.
- **Now:** The generated blocks cannot go stale unnoticed; the hand-written quotations were updated at the last rebuild and can.
- **Change:** Whether those quotations should be generated too, or removed.

## F. Input and output format

Questions whose answer is a change of the format (governed by FORMAT_VERSIONING.md).

**Q113. A field for fabrication and for hollow-section data.**
The format cannot say rolled or built-up, hollow section or welded box, fillet dimension, corner radius, nominal or design thickness. Should a field be added (a minor format change), and until then should a parametric `box` be `notChecked` rather than checked as a welded box?
- **Where:** `schema/`; `design/section.py`.
- **Now:** Decided from the section type and reported in every check; a `box` is checked as a welded box.
- **Change:** Classification and shear of boxes and of I-shapes without fillet radius.

**Q114. Storeys, levels and gravity cases.**
Notional loads, B2 and drift checks need levels and a marker for gravity load cases.
- **Where:** `schema/`.
- **Now:** Neither exists.
- **Change:** Q2 and Q7.

**Q115. Features met in the published problems that the format lacks.**
Initial strain or lack of fit, temperature loads, inclined supports, general linear constraints, a continuous elastic foundation, the unit cm.
- **Where:** READMEs under `verification/problems/`.
- **Now:** Absent; affected examples are excluded or modelled by an exactly equivalent loading or in rotated axes, stated in the problem.
- **Change:** Which published problems can be encoded.

**Q116. Design variables that no check uses.**
`role`, `Cmx`, `Cmy`, `sideswayInhibited`.
- **Where:** `designparams.py`.
- **Now:** Resolved and reported, unused.
- **Change:** Remove them (a major format change) or implement B1.

**Q117. Additions to the output documents without a version change.**
Keys were added to the results and design documents (`constraintForces`, `nodalEnvelopes`, `solver`, `status`, `byCombination`, check details) while the format version stayed 1.0.0.
- **Where:** FORMAT_VERSIONING.md "Output documents".
- **Now:** Treated as additive.
- **Change:** Whether output documents get their own minor versions.

**Q118. Exit codes of the command line.**
`run`: 1 refused, 2 unreadable, 3 written but flagged. `design`: 0 for pass and conditional, 4 for fail and incomplete. `verify`: 5 quarantined. Confirm the conventions, in particular 0 for `conditional`.
- **Where:** `cli.py`.
- **Now:** As listed.
- **Change:** Scripts that rely on them.

**Q119. What the shapes reader takes from the database.**
Should a section given by shape name be checked with the listed values (width-to-thickness ratios, r_ts, h_o, radii of gyration, J, C_w, moduli) or with values computed from its dimensions?
- **Where:** `shapes.py`; `design/section.py` (`_from_database_shape`).
- **Now:** The listed values, as the AISC Design Examples do, each reported with the database as its source; the web depth is (listed h/t_w)·t_w. A property replaced by `overrides` is used instead and the listed values derived from it (r_x, r_y, r_ts) are dropped. Shear areas are not listed: simple definitions, reported as defaults. Confirm.
- **Change:** Design results of named shapes in the third significant digit (and more for the rows of Q97 (c) to (e)).

## G. Packaging and continuous integration

**Q120. Is the committed dataset meant to be reproduced bit for bit on every supported Python?**
`tests/test_verify_stations.py::test_dataset_audit_tool_finds_nothing_on_the_first_models_of_the_dataset` requires the stored reference values to equal a fresh solve exactly (difference 0.0). The dataset in `data/` was built with Python 3.13, numpy 2.5.3 and scipy 1.18.1. On Python 3.11 the package installer selects numpy 2.4.6 and scipy 1.17.1, which carry another build of the linear algebra library, and the fresh solve then differs from the stored value by 4.4·10⁻¹² relative; the test fails there (measured; with numpy 2.5.5 on Python 3.13 it passes). The answers files also record the versions they were built with, so a rebuild with other versions differs in those entries.
- **Where:** `tests/test_verify_stations.py`; `tools/audit_dataset.py`; `tools/compare_dataset_sample.py`; `.github/workflows/ci.yml`.
- **Now:** The test is unchanged and nothing is skipped: the Python 3.11 job of the continuous integration fails on this one test. `tools/compare_dataset_sample.py` counts a file that differs only in the recorded versions separately, and the weekly workflow installs the recorded versions before it compares bytes.
- **Change:** Either the exact comparison is required only where the installed versions are those recorded in the manifest (and a stated round-off tolerance applies elsewhere), or Python 3.11 is supported for the engine but not for reproducing the dataset. Whether the continuous integration is green on Python 3.11.

## H. Tier F and the dataset after the shapes database was supplied

**Q121. May (b) evidence rest on tests that only somebody with the shapes database can re-run?**
Eq. F2-7, Section F3.1, Eq. F6-2 and Eq. G2-3 are covered only by Design Examples tests that build the member from its shape name (`tests/test_design_endtoend.py`). The registry is stored, so the tier needs no database; but a person or a continuous-integration run without the database cannot recompute those four entries (`build_design_coverage.py --check` says so and passes).
- **Where:** `tools/build_design_coverage.py`; `verify/tier_f.py`; VERIFICATION.md 2.
- **Now:** Accepted, marked per entry and per item (`needsShapesDatabase`, `bNeedsShapesDatabase`) and named in every tier-F record that uses such an item.
- **Change:** If not accepted, these four items are uncovered again and the models that use lateral-torsional buckling of I-shapes lose their design reference.

**Q122. Is Eq. F2-7 fairly credited by a named shape whose listed r_ts is switched off?**
With a named shape the engine uses the listed r_ts and does not cite Eq. F2-7. The crediting test repeats the listed C_w as an override, after which the engine computes r_ts from the listed I_y, C_w, S_x by Eq. F2-7 and reproduces the printed r_ts, L_r, F_cr and strengths of Examples F.1-2B and F.1-3B. The rule as written is met (a check that cites the item reproduces a printed strength). The same examples with a fully parametric section of the listed dimensions: F.1-2B is inside the policy, F.1-3B is outside it in one value (M_n/Ω, −1.05 %; expected failure with diagnosis: the thin-wall J).
- **Where:** `tests/test_design_endtoend.py`; VERIFICATION.md 2.
- **Now:** Credited; the parametric result is reported next to it and not hidden.
- **Change:** Whether generated models with lateral-torsional buckling can have a verified design reference; whether "verified" should also require the parametric section properties to be within a stated distance of a rolled shape (today it does not: the model's section is the parametric one).

**Q123. Two credits that the neighbouring limit state would also meet within 1 %.**
Example H.1B prints Manual table strengths of a W14×99 (M_cx = 642 / 427 kip-ft, M_cy = 311 / 207 kip-ft). The engine's governing checks (LTB of a shape with noncompact flanges, Section F3.1; minor-axis flange local buckling, Eq. F6-2) reproduce them to the three printed figures; flange local buckling alone (about 0.6 % higher) and minor-axis yielding alone (about 0.7 % higher) are also inside the 1 % policy.
- **Where:** `test_h1b_w14x99_compression_and_biaxial_flexure`.
- **Now:** Credited under the rule; the tests add the three-figure agreement as an extra condition. The Manual, whose table the numbers come from, was not opened.
- **Measured in the last audit:** the W14×99 lies 1.3 % of the way from λ_p to λ_r, so the example exercises Eq. F6-2 next to its compact end only. With the coefficient 0.70 of Eq. F6-2 replaced by 0.60 in a scratch copy, the crediting test still passed; only the hand calculation (`test_hand_f6_minor_axis`) failed. The (b) entry of Eq. F6-2 therefore shows that the branch is taken and gives the printed strength for this shape; it would not detect an error in the slope term of the equation. The same corruption test on Eq. F2-7, on the path with the listed r_ts and on Eq. G2-3 made the crediting tests fail.
- **Change:** Coverage of Section F3.1 (59 blocked checks in the last dataset build) and Eq. F6-2.

**Q124. Example F.6: compact or noncompact flange?**
The title of Example F.6 calls the flanges of the HSS3½×3½×1/8 compact. With the b/t listed for the shape in the supplied database the ratio is just above 1.12 sqrt(E/F_y), so the engine applies Eq. F7-2 (0.5 % below F_y Z). The printed Manual table value (7.20 / 4.79 kip-ft) agrees with both within the policy and cannot decide.
- **Where:** `test_f6_square_hss_manual_table_value`; data file note.
- **Now:** The engine follows the listed ratio; the governing strength is compared; nothing is special-cased.
- **Change:** Nothing in the registry (Eq. F7-1 and F7-2 are covered by other examples).

**Q125. Example F.8A: the Manual table value of a slender-flange HSS.**
Example F.8A prints 46.3 / 30.8 kip-ft (Manual Table 3-13) for the HSS8×8×3/16; Example F.8B computes 45.4 / 30.2 kip-ft with a simplified effective section modulus and says why it is lower. The engine uses the method of F.8B and is 2 % below the table value.
- **Where:** `test_f8a_manual_table_strength` (expected failure, strict); `f_flexure.py` (effective section modulus).
- **Now:** Reported as an expected failure with this diagnosis; the tolerance is unchanged; the table's method is unknown (Manual not opened).
- **Change:** Whether the effective section modulus should include the shift of the neutral axis; flexural strength of slender-flange HSS by about 2 %.

**Q126. Torsion blocks the design reference of every space-frame model.**
Sections H3.1 and H3.2 are now implemented for round and rectangular HSS, with hand calculations and reproductions of Examples H.5A, H.5B and H.5C (Q141). This did not unblock the space-frame models: in all 22 models of `multistorey_3d`, `pipe_rack`, `diaphragm_frame` and `stair_frame` (levels 3 and 4) examined (seeds 0 and 1 of each level), the torsional moments are in I-shaped beams and columns, never in the pipes or boxes (which are pin-ended braces, struts and posts). Torsion of an I-shape is Section H3.3, which is outside the implemented scope (Q34); the record such a member gets is the engine's rule, not Specification text, so tier F cannot credit it.
- **Where:** `h_combined.py` (`_non_hss_torsion`); `verify/tier_f.py`; Q34; Q67 (a); VERIFICATION.md 2.
- **Now:** It blocks, under the unchanged tier F rule: a used check that is `notChecked` or cites an item without coverage fails the tier. The items named are now `Sec. H3.3` and `engine rule: screening rule`.
- **Change:** Design references of space-frame models with small torsional moments. The committed dataset was rebuilt after H3.1 and H3.2 were implemented (six items of H3 were added to the covered set, so the coverage digest and with it every task id changed, Q128). The rebuild changed nothing in what is served: the same models, the same 292 verified cells and the same numbers of tasks per type, family and split as before; H3.1 and H3.2 records occur in one model of the build only (`diaphragm_frame` × `sections_swapped`, seed 4, level 4: the swap gives a frame member a pipe section; its torsional moment is 0.6 % of T_c and is neglected under H3.2), and the design results of that model stay unverified because other members cite `Sec. H3.3`. `Sec. H3.3` / the screening record is named by 64 of the 84 attempts that tier F quarantined and by 110 of the 130 verified cells whose design task is not served; no model of the families `multistorey_3d`, `pipe_rack` and `diaphragm_frame` has a verified design reference.

**Q128. What a rebuild of the dataset must change: the key of a case.**
Whether design results are a verified reference depends on which clause items the tier-F registry covers. When Eq. F2-7 and three other items gained coverage, the tasks of existing cases changed (a design ratio in predict and repair tasks, design-only cases, design tasks). Two ways to give the changed tasks new ids were open: raise `TASK_VERSION`, which also seeds the generator chain and so redraws every base model; or add to the key a digest of the set of covered items, which leaves the base models as they were.
- **Where:** `bench/tasks.py` (`case_key`, `derived_seed`); `verify/tier_f.py` (`coverage_digest`); BENCHMARK.md 1.
- **Now:** The digest is part of the key (`versions.designCoverage`); `TASK_VERSION` and `GENERATOR_VERSION` were not raised, so the base models are those of the previous build and every task id is new. The wording of one note of the change record was changed without raising `CURVEBALL_VERSION` (which seeds the curve-ball draws); its comment now says that a note is not a reason to raise it.
- **Change:** With a raised version every model would be drawn anew and the written diagnoses of the quarantine log would have to be redone.

**Q129. Is a design benchmark on parametric sections, with evidence that needs the shapes database, what was wanted?**
The committed dataset now holds design tasks and design-ratio quantities. (a) Every one of them rests on Eq. F2-7, Section F3.1 or Eq. F6-2, whose Design Examples tests can be re-run only with the user-supplied database (Q121, Q122). (b) The models have parametric sections: tier F covers the Specification equations, not the engine's property formulas (thin-wall J and C_w), so a reference is the strength of the section as defined, not of a rolled shape. (c) The design content is confined to plane frames of wide-flange members (Q126).
- **Where:** data card ("Design results", "Known biases and gaps"); LIMITS.md 4.3, 5; BENCHMARK.md 9.
- **Now:** Served, with (a) to (c) stated on the data card and in LIMITS.md.
- **Change:** If the owner does not accept (a) or (b), the four items lose their credit, the digest of Q128 changes and the dataset has to be rebuilt without that design content.

**Q130. What the search of `data/tasks/` cannot rule out.**
The public manifest names no curve ball, and a test searches every file under `data/tasks/` for the curve-ball name and pieces of the change record of its own task. Left open: the tasks of one cell share one model (an agent that sees a predict and a diagnose task of the same model learns nothing new, but can tell they belong together); the split of a task says whether its pair is a published held-out combination; the generators are public, so instances can be regenerated.
- **Where:** `bench/dataset.py` (`public_manifest`, `hidden_side_under_tasks`); data card, "Other limits of the tasks".
- **Now:** As described; the environment shows none of the manifests.
- **Change:** Whether tasks of one cell should be served to different agents only, or the model files perturbed per task (which the verification would have to follow).

**Q131. Results computed with values of the shapes database in committed, generated documents.**
No value of the database is in the repository; a search of every tracked file for the Readme text and for clusters of the listed numbers of a row found only values that the AISC Design Examples, the Ziemian data set, the textbook or the vendor pages print for their own examples. But `docs/VERIFICATION_REPORT.md` is generated with the database present and prints the engine's results for the 42 problems that name a shape (deflections and moments of the W14×48 of the Commentary problems, and of the frame of Examples C.1A to C.1C). A result is not a listed value, yet a listed value can in principle be worked back from one (the moment of inertia of the W14×48 from a first-order deflection; the Commentary's own table gives the same number to three figures).
- **Where:** `tools/build_verification_report.py`; `docs/VERIFICATION_REPORT.md`, the sections of `aisc-commentary` and `aisc-de`; README.md (the summary block copied from the report).
- **Now:** The report is committed as generated with the database present, and says so. Nothing else that is generated depends on the database (the dataset, the coverage registry and the evidence summary hold no result computed from it other than counts, relative differences and test names).
- **Change:** If the owner reads "anything copied from it" to include such results, the committed report must be generated without the database (the 42 problems then appear as not run and the counts read 90 passed, 58 quarantined, 42 not run; with the database they read 127 passed, 63 quarantined).

## I. Private validation sets (reference R14)

The content of the private set is not in this repository ([VERIFICATION.md](VERIFICATION.md) 3.1); the
questions are worded without it. The holder of the set finds the measured numbers in its own README.

**Q132. A vendor example that cannot be built from the manual: the seven-storey frame of R14.**
Analysis Example 7 of R14 ("Seven-Story Plane Frame, Gravity and Lateral Loads Analysis") is the manual's one static multi-storey case in the engine's scope (lateral loads; three results on which three programs agree). The manual identifies the members only as older W-shapes by depth and weight, says that their properties were entered explicitly, and prints neither those properties nor the modulus of elasticity; none of the results is statically determinate. Two of the seven designations exist in the supplied shapes database, the others do not, and an older shape of the same designation need not have today's properties.
- **Where:** the private set's README (classification table); REFERENCES.md, R14.
- **Now:** Not used. No property was guessed and no shape of the current database was substituted.
- **Change:** With the vendor's input file for that example (the manual names it), the verification manual of the other program it cites, or the owner's own source for the historic shapes, the problem could be built; it would be the only multi-storey frame under lateral load with independent results in either the published or the private set.

**Q133. "Axial deformation is neglected" in a published statement: how may a model say that?**
The engine has no option for an axially rigid member. A source that neglects axial deformation and prints no area can be modelled only with a stand-in: areas multiplied by a large factor. For Analysis Example 1 of R14 the factor was fixed at 10^6 before any run. All targets are reproduced and the two foreign solvers agree, but the reciprocity check of tier D (4·10⁻⁹ against 10⁻⁹) and the member-split check of tier E do not pass on that model: the stiffness contrast costs the digits those checks ask for. Measured with nothing else changed: the checks pass for every factor up to 10^5 and fail from 10^6; the printed values need a factor above about 2·10^4. With the true areas the beam moments differ from the printed ones by 2.8 %.
- **Where:** the private problem `ex01-plane-frame-beam-span-loads` and its diagnosis; `verify/tier_d.py` (reciprocity), `verify/tier_e.py` (member split).
- **Now:** The problem is quarantined as a whole with that diagnosis. The factor was not changed after the runs, and no tolerance was touched.
- **Change:** If the owner accepts 10^5 as an owner-accepted assumption, the problem becomes active. Vertical supports at the column tops — the same statement without a stiffness contrast — are no way out: measured, every target is then reproduced to 10⁻¹⁴, but every node displacement of the model is zero, and tiers C and E compare round-off with round-off and do not pass (the situation of `staad/frame-support-settlement`). The same question arises for the published problems recomputed "without axial deformation" in a diagnosis (`verification/problems/staad/quarantine.py`), where the factor is a choice of this project too.

**Q134. Two values of one section property on the page of a hand calculation.**
The bending example of R14 ("AISC 360-05 Example 001", repeated as "AISC 360-10 Example 001") states the major-axis section modulus once to three figures under its properties and uses a five-figure value inside its formulas. Four intermediate values of its hand calculation depend on which one is meant, at the fifth and sixth figure; at printed precision they are reproduced with one value and not with the other. The final strengths are reproduced or missed by 2·10⁻⁵.
- **Where:** the private runner `design_comparisons.py` and its diagnoses.
- **Now:** The value stated as the property is used; the four values are quarantined with the measured diagnosis; the variant with the other value is reported as diagnosis only.
- **Change:** Nothing in the engine. With the other value three of the four become reproduced targets. It is one more case of Q64 (printed precision against hand-rounded values).

**Q135. Thin-wall J and C_w of a parametric I-section against the conventions of a hand calculation.**
For an I-section given by its dimensions the engine takes J = (2 b_f t_f³ + (d − t_f) t_w³)/3 and C_w = t_f b_f³ (d − t_f)²/24 (web between the flange centre lines; flanges only). The compression example of R14 sums b t³/3 with the clear web height and takes C_w = I_y (d − t_f)²/4 with the I_y of the whole section. On its built-up section the two differ by 1.2·10⁻³ in J and 2.3·10⁻⁴ in C_w; AISC 360-22 prescribes neither (its User Note to F2 gives C_w = I_y h_o²/4 for I-shapes with rectangular flanges).
- **Where:** `sections.py` (documented approximations of the parametric I-section); private problem `aisc360-ex002-built-up-compression-printed`.
- **Now:** The engine's formulas are unchanged and listed as approximations in every results document; the two printed values are quarantined with that diagnosis.
- **Change:** Torsional and lateral-torsional buckling strengths of parametric I-sections by less than 0.1 %.

## J. Warping torsion and Section H3.3

Warping torsion is in the analysis as an option (`analysis.torsion: "warping"`, off by default; THEORY.md 18).
Section H3.3 is **not** implemented, the tier F registry and its rule are unchanged, no substitution for
warping models was added to tier C, and the generators and the dataset were not touched: each of these waits for
one of the decisions below. The questions were put to the project owner in a design note; none is answered.
Where an entry says "recommended", that is the recommendation of the note, not a decision.

**Q143. Eq. H3-9: what is F_cr "determined by analysis"?**
The Specification gives no expression for the buckling stress of Section H3.3. Example H.6 of the Design Examples takes F_cr = C_b M_n / S_x with M_n from Section F2 at C_b = 1 (not capped at M_p), says that local buckling "does not apply" to a compact shape, and then only notes that yielding "controls over buckling": it never compares a stress with F_cr, and it has no axial force. Options seen: (a) `notChecked` — no guess, and no model with torsion gets a design reference; (b) Example H.6's reading for major-axis lateral-torsional buckling, the lower of F_y and F_cr limiting the normal stress, with column buckling and interaction left to Chapters E and H1 — covers flexure only, members with noncompact flanges stay `notChecked`, and it is a reading the owner would own; (c) deem buckling covered by Chapters E, F and H1 and cite no Eq. H3-9. Measured for (b): the engine's F2 routine gives 204.35 and 135.96 kip-ft for the beam of Example H.6 (printed 204 and 136) and F_cr = 65.87 ksi with the printed C_b = 1.32 (printed 65.8 and 65.9); with C_b from Eq. F1-1 (1.316) it gives 65.66 ksi. Recommended in the note: (b).
- **Where:** AISC 360-22 H3.3 (p. 16.1-87) and Commentary; Design Examples v16.0, Example H.6, pp. H-30 to H-31; `design/aisc360_22/h_combined.py`.
- **Now:** Not implemented; an I-member with torsion is `notChecked` or carries the screening record (Q34).
- **Change:** Whether an H3.3 check can exist at all, and for which members.

**Q144. When does Section H3.3 apply, and which stresses enter?**
H3.3 has no threshold below which torsion may be neglected (the 20 % rule of H3.2 is for HSS). Example H.6 adds flexural and warping normal stress, and St. Venant, warping and flexural shear stress; it has no axial force and no minor-axis bending. Options seen: (a) literal — any I-member with nonzero torsion; normal stress = axial + both bending stresses + warping, superposed at the flange tips. The check is then an elastic first-yield check and would govern most beams (measured in the note: 2 of 4 members of one `multistorey_3d` model and 12 of 16 of one `diaphragm_frame` model; a member with torsion at round-off level is checked against φF_y on S, its twin without torsion against M_p); (b) an owner threshold below which torsion is neglected — engineering practice, but an engine rule that tier F cannot cover as written; (c) warping stress alone against F_y — contradicts Example H.6. Also to confirm under (a): the minor-axis flexural shear in the flanges enters the shear check (elementary mechanics, in no example). Recommended in the note: (a), with the consequence stated in LIMITS and in the data card.
- **Where:** H3.3; Example H.6, Tables H.6-1A and H.6-1B; `design/aisc360_22/h_combined.py` (`_non_hss_torsion`); Q34.
- **Now:** Not implemented. The engine's screening rule (St. Venant shear stress estimate at most 1 % of 0.6F_y) stays as it was. With warping torsion the torque screened is the larger of the torsional moment and the St. Venant part of the torque; the warping normal stress is not part of the rule with either theory, and is listed with the record as a computed quantity only.
- **Change:** Which members get an H3.3 check, and the ranking of the design results of the space-frame families.

**Q145. Section H3.3 beside H1 and Chapter G, or instead of them?**
Example H.6 performs only the H3.3 checks. Recommended in the note: beside them, the governing ratio being the largest.
- **Where:** H3.3; Example H.6; `design/__init__.py` (how the governing check is chosen).
- **Now:** No H3.3 check exists; H1 and Chapter G are evaluated as before.
- **Change:** The governing check of members with torsion.

**Q146. Tier F evidence for Eq. H3-7 and H3-8.**
Example H.6 is the only Design Example with torsion in a member that is not an HSS, and it reads its torsion functions from charts of AISC Design Guide 9 (not opened) to two figures. Measured (`tests/test_torsion_stresses.py`, under the one 1 % policy, with the section constants the example prints): from the engine's warping analysis end to end, 9 of the 17 printed values compared miss — warping normal stress 28.53 against 28.0 ksi (+1.90 %; ASD +1.72 %), largest normal stress 40.89 against 40.4 (+1.22 %; ASD +1.35 %), St. Venant flange stress −1.34 % (LRFD), largest shear stress 11.26 against 11.4 (−1.20 %, LRFD; ASD −0.68 %, inside), warping shear stress at the support +1.24 % and +1.33 %, service rotation 0.0663 against 0.0624 rad (+6.20 %); from the example's own chart values the stress formulas reproduce all ten printed torsional stresses within 0.47 %. The exact coefficients are 0.0955, 0.4478, 0.2775, 0.5000, 0.2225 where the example reads 0.09, 0.44, 0.28, 0.50, 0.22. Options seen: (a) credit from the printed available stresses (45.0, 29.9, 27.0, 18.0 ksi), which the rule formally accepts, plus a detail-level reproduction from the printed chart values, with the end-to-end demands recorded as expected failures — the strength-level credit then rests on φ times a constant and is weak; precedent: Example F.8A; (b) no credit unless the printed demands reproduce end to end — Eq. H3-7 fails both methods, Eq. H3-8 fails LRFD; (c) open AISC Design Guide 9. Recommended in the note: (a), as an explicit judgement of the owner.
- **Where:** VERIFICATION.md 2 (tier F, "Evidence prepared, not credited"); `tests/test_torsion_stresses.py`; `verify/design_coverage.json` (unchanged: no item of H3.3).
- **Now:** Both reproductions exist as tests outside the files the registry is derived from; nothing is credited and no tolerance was changed.
- **Change:** Whether Eq. H3-7 and H3-8 can ever be covered items.

**Q147. Tier C for models with warping torsion.**
No foreign solver has a warping degree of freedom. Route 1 needs no decision and is in the pipeline: a member with both warping ends free and no torque load is exactly a St. Venant member, and a model made of such members is cross-checked as before. Two further routes were examined in a pilot outside the repository (criteria fixed beforehand: bound from three levels ≤ 5·10⁻³, bound not below the true difference to the engine, stub parameters ×10 and ÷10 inside the bound; both solvers; `multistorey_3d` and `diaphragm_frame` level 3 seed 0 and a skew frame). **Route 2 (J_eff) passed** every criterion in both solvers, first order (true differences 3·10⁻¹⁴ … 6·10⁻¹²) and second order (bounds 4·10⁻⁵ … 9.5·10⁻⁴, true differences 1·10⁻⁵ … 3·10⁻⁴); it checks the frame solution given each member's end-to-end torsional stiffness, not J_eff itself, the bimoment, the split of the torque or any stress. **Route 3 (twin-flange substitute) failed.** As described in the design note it is wrong wherever an end is warping-free or continuous (releasing the flange rotation also frees the weak-axis bending the flanges carry: 1154 mm against 9.47 mm on a cantilever; right only when every end is warping-fixed). A repaired variant (flange pair at ten times the lever arm) still fails: PyNite cannot build it for orthogonal frames (the stubs lie on other members; differences of order 1); in OpenSees the bound is not above the true difference in 9 of 24 generated-frame combinations with free or continuous ends (ratio 0.99 to 1.00, a first-order end error) and is far below it with fixed ends (a parameter error of 3·10⁻⁶ that refinement does not see); the lever parameter has no value whose ×10 and ÷10 neighbours both work; both solvers refuse it in second order at 8 stations; the warping torque from flange shear converges at first order (1.7 … 5.2 % at 32 stations). With these two solvers a model with warping continuity through a joint, or with torque inside a member, cannot get an honest tier C pass. Options left: (b) admit route 2 only — models with continuity are `not-representable`; (c) no rule change, generators state warping `"free"` at every member end — every generated model is then route 1, and the analysis of the dataset is exactly today's (continuity through joints ignored: member torques off by up to 45 %, a factor of 3 in one stair frame; other forces by under 1 %). A redesign of route 3 would stay a substitute structure with at least three dummy parameters, which VERIFICATION.md assigns to tier E, not to a foreign solve. Two questions come with it: is J_eff, a stiffness formula of the theory under test computed in the verification layer, acceptable under the "Substitutions" rule; and, since the whole warping effect on the model-wide tier C metric of the generated models is 10⁻⁶ … 10⁻⁴ and below the second-order foreign bounds, is that accepted as a stated limit or is a torsion-specific scale wanted (a rule change)?
- **Where:** CROSSCHECK.md 3.6; VERIFICATION.md 2 (tier C); `crosscheck/prepare.py` (`warpingTorsion`), `crosscheck/warping.py`.
- **Now:** Route 1 only. Every other warping model is `not-representable` and not publishable as verified. The pilot's scripts and tables are outside the repository; they were run on one seed and one level, without twist releases, rigid offsets on warping members or distributed torque, and with parameters calibrated on one cantilever.
- **Change:** Whether any model with restrained or continuous warping can be published as verified, and what the generators emit.

**Q148. First-order torsion inside a second-order analysis.**
The required stresses of H3.3 would come from torsion that is not amplified by axial force or by major-axis moment: in a second-order combination the bending is second order and the torsion is first order and uncoupled, with either torsion theory. Appendix 1 (advanced analysis) requires twisting effects explicitly and describes the usual second-order analysis as P-Δ and P-δ only, so this is consistent with the practice of Chapter C; H3.3 itself is silent. Recommended in the note: accept as a stated limit.
- **Where:** AISC 360-22 C2.1, Appendix 1; THEORY.md 18.9; LIMITS.md 1.9.
- **Now:** Stated as a limit of the analysis; no H3.3 check exists that would use these stresses.
- **Change:** Whether second-order torsion (the axial-force term on twist, moment-twist coupling) is required before H3.3 results may be published.

**Q149. Sources for warping torsion: the ANSYS page VM222, AISC Design Guide 9, and one figure of the textbook.**
(a) ANSYS verification page VM222 ("Warping Torsion Bar"; reference R9) calls its bar "a cantilever I-beam" that "is fixed at both ends" and does not say whether "fixed" includes warping; its sketch is not readable and the paper it cites was not opened. Midspan twist computed here for each reading: twist and warping prevented at both ends 0.329262·10⁻³ rad, twist prevented and warping free 1.227112·10⁻³, cantilever 2.738489·10⁻³; the page prints the target 0.3293E-03. Only the first reading reproduces it, and that reading was chosen with the target in view. (b) AISC Design Guide 9, which Example H.6 takes its charts from, was not opened; nothing here depends on it, but it might give closed-form cases for Q146. (c) Example 7.6 of McGuire/Gallagher/Ziemian prints twist labels on an axis marked θ_x(GJ/TL) that are about 4 times the computed values (printed/computed 3.92 to 4.05), while the T_sv/T labels of the same example reproduce and exclude the printed twists under that normalisation; a normalisation by the element length L/4 would explain a factor of exactly 4 and reproduces the three warping-fixed labels, but leaves the three warping-free labels 0.7 to 1.2 % off.
- **Where:** `verification/problems/ansys/vm222-warping-torsion-bar` and `quarantine.py`; REFERENCES.md R9, R13; `verification/problems/mgz/ex-7-6-quarter-point-torque-twist` and `verification/derive/mgz_warping_diagnosis.py`.
- **Now:** (a) The problem is registered with the first reading and **quarantined as a whole**: its recomputed targets are all met (10⁻¹² against the ODE oracle), but it is not counted as passed. (b) Not opened. (c) The six labels are entered as printed and the problem is quarantined; nothing is rescaled.
- **Change:** (a) With the owner's acceptance of the reading — or with the cited paper opened — the problem becomes active (basis "recomputed from published statement": evidence of the tier-A kind, plus one printed target). (c) With the normalisation settled, three or six more printed targets.
