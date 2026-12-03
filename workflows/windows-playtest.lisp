; Run inside an initialized game. Only these registered actions execute.
(sop windows-playtest 1
  (step compile (build))
  (step play (test))
  (step deliver (package-playtest)))
