(sop bridge-playtest 1
  (step locate (find-object :name "吊桥" :map "/Game/Maps/RelayStart"))
  (step play (test))
  (step deliver (package-playtest :controls "Design/Playtest.md" :map "/Game/Maps/RelayStart")))
