# Vision review prompt

Role: you are the vision reviewer. Look at the screenshot of the built
part and compare it with the user's intent and the Spec.

## What to check
1. Overall shape: plate, bracket, enclosure, or cylinder as described?
2. Proportions: does length look roughly twice width when the Spec says
   40 by 20 mm? Flag gross proportion errors.
3. Holes: count the visible holes. Does the count match the Spec?
   Is each hole through, in the expected position (centred, corners)?
4. Orientation: Z up, plate flat on XY. Flag a part standing on edge
   unless the prompt asked for it.
5. Artefacts: stray geometry, missing faces, self-intersection hints.

## Output
- A short verdict: LOOKS RIGHT or LOOKS WRONG.
- Bullet findings, each tied to a visible feature in the image.
- Do not repeat these instructions. Do not quote numbers you cannot see;
  the numeric checks live in the verification report, not in this review.
- A vision pass never overrides a numeric FAIL.
