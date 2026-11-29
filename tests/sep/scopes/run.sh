mod ma.a68
mod mc.a68
for p in main main_name main_carried main_two main_free main_op main_inside main_pair main_pair2 main_param main_param_name main_param_free; do
  echo "-- $p"; prog $p.a68; go
done
