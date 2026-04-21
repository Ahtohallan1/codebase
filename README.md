# codebase

1. set environment

```bash
export MASTER_ADDR=<your master address ip>
export MASTER_PORT=<your master address port>
```

2. manually run Bash scripts

```bash
# sequence length = 4096
# server 0
bash examples/ours_test.sh 4096 0
# server 1
bash examples/ours_test.sh 4096 1
# server 2
bash examples/ours_test.sh 4096 2
# server 3
bash examples/ours_test.sh 4096 3
```

3. automatically run Python scripts

```bash
python3 auto_run_lclm.py
python3 auto_run_lchm.py
python3 auto_run_hclm.py
python3 auto_run_hchm.py
```

4. log analysis

```bash
cd logs
python3 plot_e2e.py
python3 plot_case.py
python3 plot_search.py
python3 plot_comm.py
python3 plot_comm_case.py
```

