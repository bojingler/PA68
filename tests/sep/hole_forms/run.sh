cc -O1 -shared -fPIC forms.c -o libforms.so
GOFLAGS="-L ."; export LD_LIBRARY_PATH="$PWD"
for form in itself closed cast operator no_parameters private value in_texts; do
  echo "-- $form"; rm -f prog; mod "$form.a68"; prog "main_$form.a68" -L .; go
done
