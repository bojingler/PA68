/* (X235) a library that needs a function a C object given to the link defines (cobj.c) */
long cobj_base(void);
long needobj_val(void) { return cobj_base() + 1; }
