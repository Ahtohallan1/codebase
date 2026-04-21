import json 
from megatron.core.pipeline_parallel.zerobubble.scheduler.graph import ScheduledNode, FuncType, CommDirection

def update_my_schedule(stage, my_schedule_type):
    schedules = None
    schedule_config = f'my_scheduler/{my_schedule_type}.json'
    with open(schedule_config, 'r') as f:
        schedules = json.load(f)
    schedules = schedules[stage]
    new_schedules = []
    for schedule in schedules:
        if schedule['type'] in ['F', 'B', 'BW']:
            new_schedule = ScheduledNode(
                type = FuncType[schedule['type']],
                stage = stage,
                microbatch = schedule['microbatch'],
                chunk = schedule['chunk'],
                seq_split_idx = 0,
                layer_group_idx = schedule['layer_group_idx'],
                recv_peer_stage = schedule['recv_peer_stage'],
                send_peer_stage = schedule['send_peer_stage'],
                need_recompute = schedule['need_recompute'] if 'need_recompute' in schedule else False
            )
        elif schedule['type'] in ['W', 'R']:
            new_schedule = ScheduledNode(
                type=FuncType[schedule['type']],
                stage=stage,
                microbatch=schedule['microbatch'],
                chunk=schedule['chunk'],
                seq_split_idx=0,
                layer_group_idx=schedule['layer_group_idx']
            )
        else:
            new_schedule = ScheduledNode(
                type = FuncType[schedule['type']],
                stage = stage,
                microbatch = schedule['microbatch'],
                chunk = schedule['chunk'],
                seq_split_idx = 0,
                layer_group_idx = schedule['layer_group_idx'],
                comm_direction = CommDirection[schedule['comm_direction']]
            )
        new_schedules.append(new_schedule)
    return new_schedules
