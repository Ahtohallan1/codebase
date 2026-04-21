def get_1f1b():
    def add_F(schedule, stage, fwd_idx):
        if stage != 0:
            schedule.append({
                "type": "RECV_FORWARD",
                "microbatch": fwd_idx,
                "chunk": 0,
                "layer_group_idx": stage,
                "comm_direction": "PREV"
            })
        recv_peer_stage = stage - 1 if stage > 0 else None
        send_peer_stage = stage + 1 if stage < 3 else None
        schedule.append({
            "type": "F",
            "microbatch": fwd_idx,
            "chunk": 0,
            "layer_group_idx": stage,
            "recv_peer_stage": recv_peer_stage,
            "send_peer_stage": send_peer_stage,
            "need_recompute": False
        })
        if stage != 3:
            schedule.append({
                "type": "SEND_FORWARD",
                "microbatch": fwd_idx,
                "chunk": 0,
                "layer_group_idx": stage,
                "comm_direction": "NEXT"
            })
    def add_B(schedule, stage, bwd_idx):
        if stage != 3:
            schedule.append({
                "type": "RECV_BACKWARD",
                "microbatch": bwd_idx,
                "chunk": 0,
                "layer_group_idx": stage,
                "comm_direction": "NEXT"
            })
        recv_peer_stage = stage + 1 if stage < 3 else None
        send_peer_stage = stage - 1 if stage > 0 else None
        schedule.append({
            "type": "BW",
            "microbatch": bwd_idx,
            "chunk": 0,
            "layer_group_idx": stage,
            "recv_peer_stage": recv_peer_stage,
            "send_peer_stage": send_peer_stage
        })
        if stage != 0:
            schedule.append({
                "type": "SEND_BACKWARD",
                "microbatch": bwd_idx,
                "chunk": 0,
                "layer_group_idx": stage,
                "comm_direction": "PREV"
            })
    
    schedules = []
    for stage in range(4):
        schedule = []
        fwd_idx = 0
        bwd_idx = 0
        # warmup
        while fwd_idx < 4 - stage: 
            add_F(schedule, stage, fwd_idx)
            fwd_idx += 1

        # steady
        while fwd_idx < 8:
            add_B(schedule, stage, bwd_idx)
            bwd_idx += 1

            add_F(schedule, stage, fwd_idx)
            fwd_idx += 1

        # cooldown
        while bwd_idx < 8:
            add_B(schedule, stage, bwd_idx)
            bwd_idx += 1

        for idx in range(len(schedule)):
            if idx+1 < len(schedule) and schedule[idx]['type'] == 'SEND_BACKWARD' and schedule[idx+1]['type'] == 'RECV_FORWARD':
                schedule[idx], schedule[idx+1] = schedule[idx+1], schedule[idx]

        schedules.append(schedule)
    return schedules

def get_zbpp():
    task_order = [
        [
            ('F', 0), ('F', 1), ('F', 2), ('F', 3), ('B', 0), ('W', 0),
            ('F', 4), ('B', 1), ('W', 1), ('F', 5), ('B', 2), ('W', 2),
            ('F', 6), ('B', 3), ('W', 3), ('F', 7), ('B', 4), ('W', 4),
            ('B', 5), ('W', 5), ('B', 6), ('W', 6), ('B', 7), ('W', 7)
        ],
        [
            ('F', 0), ('F', 1), ('F', 2), ('B', 0), ('F', 3), ('B', 1), 
            ('W', 0), ('F', 4), ('B', 2), ('W', 1), ('F', 5), ('B', 3), 
            ('W', 2), ('F', 6), ('B', 4), ('W', 3), ('F', 7), ('B', 5), 
            ('W', 4), ('B', 6), ('W', 5), ('B', 7), ('W', 6), ('W', 7)
        ],
        [
            ('F', 0), ('F', 1), ('B', 0), ('F', 2), ('B', 1), ('F', 3),
            ('B', 2), ('W', 0), ('F', 4), ('B', 3), ('W', 1), ('F', 5),
            ('B', 4), ('W', 2), ('F', 6), ('B', 5), ('W', 3), ('F', 7),
            ('B', 6), ('W', 4), ('B', 7), ('W', 5), ('W', 6), ('W', 7)
        ],
        [
            ('F', 0), ('B', 0), ('F', 1), ('B', 1), ('F', 2), ('B', 2),
            ('F', 3), ('B', 3), ('W', 0), ('F', 4), ('B', 4), ('W', 1),
            ('F', 5), ('B', 5), ('W', 2), ('F', 6), ('B', 6), ('W', 3),
            ('F', 7), ('B', 7), ('W', 4), ('W', 5), ('W', 6), ('W', 7)
        ]
    ]

    def add_F(schedule, stage, fwd_idx):
        if stage != 0:
            schedule.append({
                "type": "RECV_FORWARD",
                "microbatch": fwd_idx,
                "chunk": 0,
                "layer_group_idx": stage,
                "comm_direction": "PREV"
            })
        recv_peer_stage = stage - 1 if stage > 0 else None
        send_peer_stage = stage + 1 if stage < 3 else None
        schedule.append({
            "type": "F",
            "microbatch": fwd_idx,
            "chunk": 0,
            "layer_group_idx": stage,
            "recv_peer_stage": recv_peer_stage,
            "send_peer_stage": send_peer_stage,
            "need_recompute": False
        })
        if stage != 3:
            schedule.append({
                "type": "SEND_FORWARD",
                "microbatch": fwd_idx,
                "chunk": 0,
                "layer_group_idx": stage,
                "comm_direction": "NEXT",
            })
    
    def add_B(schedule, stage, bwd_idx):
        if stage != 3:
            schedule.append({
                "type": "RECV_BACKWARD",
                "microbatch": bwd_idx,
                "chunk": 0,
                "layer_group_idx": stage,
                "comm_direction": "NEXT"
            })
        recv_peer_stage = stage + 1 if stage < 3 else None
        send_peer_stage = stage - 1 if stage > 0 else None
        schedule.append({
            "type": "B",
            "microbatch": bwd_idx,
            "chunk": 0,
            "layer_group_idx": stage,
            "recv_peer_stage": recv_peer_stage,
            "send_peer_stage": send_peer_stage
        })
        if stage != 0:
            schedule.append({
                "type": "SEND_BACKWARD",
                "microbatch": bwd_idx,
                "chunk": 0,
                "layer_group_idx": stage,
                "comm_direction": "PREV"
            })
    
    def add_W(schedule, stage, w_idx):
        schedule.append({
            "type": "W",
            "microbatch": w_idx,
            "chunk": 0,
            "layer_group_idx": stage
        })

    schedules = []
    for rank, tasks in enumerate(task_order):
        schedule = []
        for task in tasks:
            if task[0] == 'F':
                add_F(schedule, rank, task[1])
            elif task[0] == 'B':
                add_B(schedule, rank, task[1])
            elif task[0] == 'W':
                add_W(schedule, rank, task[1])
        schedules.append(schedule)
    return schedules
    

def get_interleaved_1f1b():
    task_order = [
        [('F', 1, 0), ('F', 2, 0), ('F', 3, 0), ('F', 4, 0), ('F', 1, 1), ('F', 2, 1), ('F', 3, 1), ('F', 4, 1), ('F', 5, 0), ('F', 6, 0),
         ('F', 7, 0), ('B', 1, 1), ('F', 8, 0), ('B', 2, 1), ('F', 5, 1), ('B', 3, 1), ('F', 6, 1), ('B', 4, 1), ('F', 7, 1), ('B', 1, 0),
         ('F', 8, 1), ('B', 2, 0), ('B', 3, 0), ('B', 4, 0), ('B', 5, 1), ('B', 6, 1), ('B', 7, 1), ('B', 8, 1), ('B', 5, 0), ('B', 6, 0),
         ('B', 7, 0), ('B', 8, 0)],
        [('F', 1, 0), ('F', 2, 0), ('F', 3, 0), ('F', 4, 0), ('F', 1, 1), ('F', 2, 1), ('F', 3, 1), ('F', 4, 1), ('F', 5, 0), ('B', 1, 1),
         ('F', 6, 0), ('B', 2, 1), ('F', 7, 0), ('B', 3, 1), ('F', 8, 0), ('B', 4, 1), ('F', 5, 1), ('B', 1, 0), ('F', 6, 1), ('B', 2, 0),
         ('F', 7, 1), ('B', 3, 0), ('F', 8, 1), ('B', 4, 0), ('B', 5, 1), ('B', 6, 1), ('B', 7, 1), ('B', 8, 1), ('B', 5, 0), ('B', 6, 0), 
         ('B', 7, 0), ('B', 8, 0)],
        [('F', 1, 0), ('F', 2, 0), ('F', 3, 0), ('F', 4, 0), ('F', 1, 1), ('F', 2, 1), ('F', 3, 1), ('B', 1, 1), ('F', 4, 1), ('B', 2, 1),
         ('F', 5, 0), ('B', 3, 1), ('F', 6, 0), ('B', 4, 1), ('F', 7, 0), ('B', 1, 0), ('F', 8, 0), ('B', 2, 0), ('F', 5, 1), ('B', 3, 0),
         ('F', 6, 1), ('B', 4, 0), ('F', 7, 1), ('B', 5, 1), ('F', 8, 1), ('B', 6, 1), ('B', 7, 1), ('B', 8, 1), ('B', 5, 0), ('B', 6, 0),
         ('B', 7, 0), ('B', 8, 0)],
         [('F', 1, 0), ('F', 2, 0), ('F', 3, 0), ('F', 4, 0), ('F', 1, 1), ('B', 1, 1), ('F', 2, 1), ('B', 2, 1), ('F', 3, 1), ('B', 3, 1),
          ('F', 4, 1), ('B', 4, 1), ('F', 5, 0), ('B', 1, 0), ('F', 6, 0), ('B', 2, 0), ('F', 7, 0), ('B', 3, 0), ('F', 8, 0), ('B', 4, 0), 
          ('F', 5, 1), ('B', 5, 1), ('F', 6, 1), ('B', 6, 1), ('F', 7, 1), ('B', 7, 1), ('F', 8, 1), ('B', 8, 1), ('B', 5, 0), ('B', 6, 0),
          ('B', 7, 0), ('B', 8, 0)]
    ]

    my_order = []
    F_tasks = []
    B_tasks = []
    for j in range(2):
        for i in range(4):
            F_tasks.append(('F', i, j))
            B_tasks.append(('B', i, 1-j))
    for j in range(2):
        for i in range(4, 8):
            F_tasks.append(('F', i, j))
            B_tasks.append(('B', i, 1-j))
    
    for idx in range(8, 4, -1):
        f_idx = 0
        b_idx = 0
        tasks = []
        while f_idx < idx:
            tasks.append(F_tasks[f_idx])
            f_idx += 1
        while f_idx < 16 or b_idx < 16:
            if f_idx < 16:
                tasks.append(F_tasks[f_idx])
                f_idx += 1
            if b_idx < 16:
                tasks.append(B_tasks[b_idx])
                b_idx += 1
        my_order.append(tasks)

        

    schedules = []

    def add_F(schedule, stage, fwd_idx, chunk):
        fwd_idx = fwd_idx - 1
        recv_peer_stage = None 
        send_peer_stage = None
        if stage != 0 or chunk == 1:
            recv_peer_stage = (stage + 4 - 1) % 4
        if stage != 3 or chunk == 0:
            send_peer_stage = (stage + 1) % 4
        
        if stage != 0 or chunk == 1:
            schedule.append({
                "type": "RECV_FORWARD",
                "microbatch": fwd_idx,
                "chunk": chunk,
                "layer_group_idx": stage + chunk * 4,
                "comm_direction": "PREV"
            })

        schedule.append({
            "type": "F",
            "microbatch": fwd_idx,
            "chunk": chunk,
            "layer_group_idx": stage + chunk * 4,
            "recv_peer_stage": recv_peer_stage,
            "send_peer_stage": send_peer_stage,
            "need_recompute": False
        })

        if stage != 3 or chunk == 0:
            schedule.append({
                "type": "SEND_FORWARD",
                "microbatch": fwd_idx,
                "chunk": chunk,
                "layer_group_idx": stage + chunk * 4,
                "comm_direction": "NEXT"
            })
    
    def add_B(schedule, stage, bwd_idx, chunk):
        bwd_idx = bwd_idx - 1
        recv_peer_stage = None 
        send_peer_stage = None
        if stage != 3 or chunk == 0:
            recv_peer_stage = (stage + 1) % 4
        if stage != 0 or chunk == 1:
            send_peer_stage = (stage + 4 - 1) % 4
        
        if stage != 3 or chunk == 0:
            schedule.append({
                "type": "RECV_BACKWARD",
                "microbatch": bwd_idx,
                "chunk": chunk,
                "layer_group_idx": stage + chunk * 4,
                "comm_direction": "NEXT"
            })
        
        schedule.append({
            "type": "BW",
            "microbatch": bwd_idx,
            "chunk": chunk,
            "layer_group_idx": stage + chunk * 4,
            "recv_peer_stage": recv_peer_stage,
            "send_peer_stage": send_peer_stage
        })

        if stage != 0 or chunk == 1:
            schedule.append({
                "type": "SEND_BACKWARD",
                "microbatch": bwd_idx,
                "chunk": chunk,
                "layer_group_idx": stage + chunk * 4,
                "comm_direction": "PREV"
            })

    for rank in range(4):
        tasks = task_order[rank]
        schedule = []

        for task in tasks:
            if task[0] == 'F':
                add_F(schedule, rank, task[1], task[2])
            elif task[0] == 'B':
                add_B(schedule, rank, task[1], task[2])

        schedules.append(schedule)
    
    return schedules


def get_hanayo():    
    task_order = [
        [
          ('F', 1, 0), ('F', 2, 0), ('F', 3, 0), ('F', 4, 0), ('F', 1, 1), ('B', 1, 1), ('F', 2, 1), ('B', 2, 1), 
         ('F', 3, 1), ('B', 3, 1), ('F', 4, 1), ('B', 4, 1), ('B', 1, 0), ('F', 5, 0), ('F', 6, 0), ('B', 2, 0),
         ('F', 7, 0), ('F', 8, 0), ('B', 3, 0), ('B', 4, 0), ('F', 5, 1), ('B', 5, 1), ('F', 6, 1), ('B', 6, 1),
         ('F', 7, 1), ('B', 7, 1), ('F', 8, 1), ('B', 8, 1), ('B', 5, 0), ('B', 6, 0), ('B', 7, 0), ('B', 8, 0)
        ],
        [
         ('F', 1, 0), ('F', 2, 0), ('F', 3, 0), ('F', 1, 1), ('F', 4, 0), ('F', 2, 1), ('B', 1, 1), ('F', 3, 1),
         ('B', 2, 1), ('F', 4, 1), ('B', 3, 1), ('B', 1, 0), ('B', 4, 1), ('B', 2, 0), ('F', 5, 0), ('F', 6, 0),
         ('B', 3, 0), ('F', 7, 0), ('F', 8, 0), ('B', 4, 0), ('F', 5, 1), ('F', 6, 1), ('F', 7, 1), ('B', 5, 1),
         ('F', 8, 1), ('B', 6, 1), ('B', 7, 1), ('B', 5, 0), ('B', 8, 1), ('B', 6, 0), ('B', 7, 0), ('B', 8, 0)
        ],
        [
         ('F', 1, 0), ('F', 2, 0), ('F', 1, 1), ('F', 3, 0), ('F', 2, 1), ('F', 4, 0), ('F', 3, 1), ('B', 1, 1),
         ('F', 4, 1), ('B', 2, 1), ('B', 1, 0), ('B', 3, 1), ('B', 2, 0), ('B', 4, 1), ('B', 3, 0), ('F', 5, 0),
         ('F', 6, 0), ('B', 4, 0), ('F', 5, 1), ('F', 7, 0), ('F', 6, 1), ('F', 8, 0), ('F', 7, 1), ('F', 8, 1),
         ('B', 5, 1), ('B', 6, 1), ('B', 5, 0), ('B', 7, 1), ('B', 6, 0), ('B', 8, 1), ('B', 7, 0), ('B', 8, 0)
        ],
        [
         ('F', 1, 0), ('F', 1, 1), ('F', 2, 0), ('F', 2, 1), ('F', 3, 0), ('F', 3, 1), ('F', 4, 0), ('F', 4, 1),
         ('B', 1, 1), ('B', 1, 0), ('B', 2, 1), ('B', 2, 0), ('B', 3, 1), ('B', 3, 0), ('B', 4, 1), ('B', 4, 0),
         ('F', 5, 0), ('F', 5, 1), ('F', 6, 0), ('F', 6, 1), ('F', 7, 0), ('F', 7, 1), ('F', 8, 0), ('F', 8, 1),
         ('B', 5, 1), ('B', 5, 0), ('B', 6, 1), ('B', 6, 0), ('B', 7, 1), ('B', 7, 0), ('B', 8, 1), ('B', 8, 0)
        ]
    ]        

    schedules = []

    def add_F(schedule, stage, fwd_idx, chunk):
        fwd_idx = fwd_idx - 1
        layer_group_idx = stage if chunk == 0 else 7 - stage
        recv_peer_stage = None 
        send_peer_stage = None
        recv_direction = None
        send_direction = None

        if chunk == 0:
            if stage != 0:
                recv_peer_stage = stage - 1
                recv_direction = "PREV"
            if stage != 3:
                send_peer_stage = stage + 1
                send_direction = "NEXT"
        elif chunk == 1:
            if stage != 3:
                recv_peer_stage = stage + 1
                recv_direction = "NEXT"
            if stage != 0:
                send_peer_stage = stage - 1
                send_direction = "PREV"
        
        if recv_direction is not None:
            schedule.append({
                "type": "RECV_FORWARD",
                "microbatch": fwd_idx,
                "chunk": chunk,
                "layer_group_idx": layer_group_idx,
                "comm_direction": recv_direction
            })

        schedule.append({
            "type": "F",
            "microbatch": fwd_idx,
            "chunk": chunk,
            "layer_group_idx": layer_group_idx,
            "recv_peer_stage": recv_peer_stage,
            "send_peer_stage": send_peer_stage,
            "need_recompute": False
        })

        if send_direction is not None:
            schedule.append({
                "type": "SEND_FORWARD",
                "microbatch": fwd_idx,
                "chunk": chunk,
                "layer_group_idx": layer_group_idx,
                "comm_direction": send_direction
            })
    
    def add_B(schedule, stage, bwd_idx, chunk):
        bwd_idx = bwd_idx - 1
        layer_group_idx = stage if chunk == 0 else 7 - stage
        recv_peer_stage = None 
        send_peer_stage = None
        recv_direction = None
        send_direction = None

        if chunk == 1:
            if stage != 0:
                recv_peer_stage = stage - 1
                recv_direction = "PREV"
            if stage != 3:
                send_peer_stage = stage + 1
                send_direction = "NEXT"
        elif chunk == 0:
            if stage != 3:
                recv_peer_stage = stage + 1
                recv_direction = "NEXT"
            if stage != 0:
                send_peer_stage = stage - 1
                send_direction = "PREV"
        
        if recv_direction is not None:
            schedule.append({
                "type": "RECV_BACKWARD",
                "microbatch": bwd_idx,
                "chunk": chunk,
                "layer_group_idx": layer_group_idx,
                "comm_direction": recv_direction
            })
        
        schedule.append({
            "type": "BW",
            "microbatch": bwd_idx,
            "chunk": chunk,
            "layer_group_idx": layer_group_idx,
            "recv_peer_stage": recv_peer_stage,
            "send_peer_stage": send_peer_stage
        })

        if send_direction is not None:
            schedule.append({
                "type": "SEND_BACKWARD",
                "microbatch": bwd_idx,
                "chunk": chunk,
                "layer_group_idx": layer_group_idx,
                "comm_direction": send_direction
            })

    for rank in range(4):
        tasks = task_order[rank]
        schedule = []

        for task in tasks:
            if task[0] == 'F':
                add_F(schedule, rank, task[1], task[2])
            elif task[0] == 'B':
                add_B(schedule, rank, task[1], task[2])

        schedules.append(schedule)
    
    return schedules



if __name__ == "__main__":
    # schedules = get_1f1b()
    # schedules = get_zbpp()
    # schedules = get_interleaved_1f1b()
    schedules = get_hanayo()
    import json 
    with open('schedule.json', 'w') as f:
        json.dump(schedules, f, indent=2)

