# Integer Affine Certificate

Inputs are `request` and integer `actual`. The source in `request.source` is a
pinned artifact. The source must contain exactly one undecorated function of
two unannotated positional arguments, with one direct return dictionary and
one output key. The expression may use integer constants, the selected
`values[input][field]`, negation, addition, subtraction and multiplication with
at least one constant affine operand. Calls, division, non-affine products,
modules, defaults, guards and further statements are outside the proof fragment.
The source is inspected as an AST and is never executed by this component.

`min`, `max` and the integer `witness` name the closed input domain. The declared
`input_contract` must enforce the integer field and cover the entire domain.
The interval image must satisfy both `output` bounds and `output_contract`.
When `subject` is supplied, `witness_subject` must match it. `actual` must equal
the affine expression at the witness. Exact rational arithmetic avoids rounding
at boundaries. Unsupported or disagreeing inputs produce an unknown certificate.

`scope` and `basis` are caller declarations preserved in the report. No unit
conversion or physical dimension inference is performed.

The separate checker validates the same narrow source grammar and evaluates
both endpoints and the witness, without using the producer's coefficients.

## Deployment Limit

The mathematical certificate concerns the pinned source, declared contracts,
and supplied witness value. `execution_binding.verdict` remains `unknown`.
The report preserves the premises that the source is the exact executed Python
function, the call has no parameters/modules/remapping/guards/later overwrite,
and the declared contracts address the same subject and positions. An unrelated
program returning the same number does not establish these premises.
Execution evidence must establish the source identity and deployment bindings.

The required claim verifies report integrity. The business conclusion remains
in `report.decision`. Three fixed cases cover the full image, a wrong witness
result, and a requested bound violated away from the witness.
