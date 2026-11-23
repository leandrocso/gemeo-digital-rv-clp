# -*- coding: utf-8 -*-
"""gera_main_conf.py <main.c do pacote> <main_conf.c>: copia main.c e acrescenta o comando `randrun` (rand_driver.inc). Nao altera o pacote do fabricante."""
import sys

src, dst = sys.argv[1], sys.argv[2]
s = open(src, encoding="utf-8").read()
a = "static void exec_line(char *line);\n"
assert a in s
s = s.replace(a, "static void cmd_randrun(char *p);\n" + a, 1)
b = '    else printf("  ! comando desconhecido: %s\\n", cmd);'
assert b in s
s = s.replace(b, '    else if (!strcmp(cmd, "randrun")) cmd_randrun(p);\n' + b, 1)
c = "int main(int argc, char **argv) {"
assert c in s
s = s.replace(c, '#include "rand_driver.inc"\n\n' + c, 1)
open(dst, "w", encoding="utf-8", newline="\n").write(s)
