import Lean

/- The input file is data. The parser and elaborator use the same environment.
   Admit only reviewed syntax trees for ordinary declarations and pure proofs.
   No header, dynamic imports, attributes, syntax extensions or user commands. -/
open Lean Elab Command

private def allowedKinds : List String :=
  let group := fun (p s : String) => (s.splitOn " ").map (p ++ ·)
  group "" "null group ident num fieldIdx hygieneInfo term!_ termIfThenElse «tacticBy_cases_:_»" ++
  group "" "«term_-_» «term_*_» «term_↔_» «term_+_» «term_<_» «term_=_» «term_≠_» «term_||_» «term_∧_» «term_∨_» «term_≤_» «term-_» «term[_]» «term∃_,_» «term¬_» «term_/_» «term_≥_» «term_>_» «term_^_» «term_∈_»" ++
  group "Lean." "«binderPred∈_» «term∀__,_» binderIdent bracketedExplicitBinders cdot cdotTk explicitBinders unbracketedExplicitBinders" ++
  group "Lean.Parser.Command." "commentBody ctor declaration declId declModifiers declSig declValEqns declValSimple definition derivingClass docComment end inductive moduleDoc namespace optDeclSig optDeriving private theorem structure structFields structExplicitBinder structSimpleBinder abbrev variable" ++
  group "Lean.Parser.Tactic." "«tactic_<;>_» cases constructor decide elimTarget exact first grind inductionAlt inductionAltLHS inductionAlts intro location locationHyp obtain omega optConfig paren rcasesPat.ignore rcasesPat.one rcasesPat.tuple rcasesPatLo rcasesPatMed refine rwRule rwRuleSeq rwSeq show subst tacticExfalso tacticHave__ tacticRfl tacticSeq tacticSeq1Indented" ++
  group "Lean.Parser.Tactic." "trivial tacticTrivial tacticAssumption assumption apply simp simpArgs simpLemma simpAll simpa induction rcases left right contradiction change have let specialize revert clear renameI unfold dsimp injection rfl split skip symm congr funext exacts tacticSeqBracketed tacticConstructor" ++
  group "Lean.Parser.Term." "anonymousCtor app arrow basicFun byTactic explicitBinder forall fun hole hygienicLParen implicitBinder instBinder letConfig letDecl letId letIdDecl matchAlt matchAlts matchAltsWhereDecls paren proj syntheticHole type typeAscription typeSpec explicit match let have show calc calcStep sort structInst structInstFields structInstField tuple" ++
  ["Lean.Parser.Termination.suffix"]

private partial def inspectTree (stx : Syntax) (allowed : Std.HashSet String) : CommandElabM Unit := do
  match stx with
  | .node _ k args =>
    unless allowed.contains k.toString do
      throwErrorAt stx "Unsupported proof syntax {k}. Use simpler Std declarations and tactics."
    for arg in args do inspectTree arg allowed
  | .missing => throwError "Incomplete syntax"
  | _ => pure ()

set_option Elab.async false
set_option maxHeartbeats 2400000
run_cmd do
  let ctx := Parser.mkInputContext (← IO.FS.readFile "proposal.txt") "Proof.lean"
  let allowed := Std.HashSet.ofList allowedKinds
  let initial ← getEnv
  let mut pos : Parser.ModuleParserState := {}
  repeat
    let (cmd, next, errors) := Parser.parseCommand ctx {env := ← getEnv, options := ← getOptions} pos {}
    if errors.hasErrors then
      for msg in errors.toList do IO.println (← msg.toString)
      throwError "Failed to parse proposal"
    if cmd.isOfKind ``Lean.Parser.Command.eoi then break
    withReader (fun r : Command.Context => {r with fileName := "Proof.lean", fileMap := ctx.fileMap}) do
      inspectTree cmd allowed
      elabCommand cmd
    pos := next
  let env ← getEnv
  for name in (← IO.FS.lines "names.txt") do
    let n := name.toName
    if initial.contains n then throwError "Not a new declaration: {n}"
    let some info := env.checked.get.find? n | throwError "Missing declaration: {n}"
    let tag := if info.isTheorem then "theorem" else "definition"
    let axioms ← Lean.collectAxioms n
    IO.println s!"PWO {name} {tag} {axioms.toList}"
  IO.println "PWO complete"
