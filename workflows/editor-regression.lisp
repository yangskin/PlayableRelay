; Check a committed revision without packaging a game.
(sop editor-regression 1
  (step compile (build))
  (step play (test)))
