mod ledger.a68
mod shop.a68
prog main.a68
go
if [ -z "$REF" ]; then
  echo "-- the ledger compiled again with another interface; the shop's interface requires the old one"
  cp ledger.a68 ledger1.a68; sed 's/^DEF PUB FLEX/DEF PUB INT extra = 1;\n    PUB FLEX/' ledger1.a68 > ledger.a68; mod ledger.a68
  step "$NC" main.a68 -o prog2
  echo "-- and the shop compiled again against it"
  mod shop.a68; prog main.a68; go
fi
