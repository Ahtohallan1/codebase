import queue
import json

class Node:
    def __init__(self, rank, mb, chunk, task):
        self.rank = rank 
        self.mb = mb
        self.chunk = chunk
        self.task = task
        self.in_degree = 0
        self.end_time = 0
        self.next_nodes = []
        self.prev_node = None
        self.next_node = None
        if task == 'F':
            self.exec_time = 7
        elif task == 'B':
            self.exec_time = 15
        else:
            self.exec_time = 10
    
    def add_next_node(self, node):
        if self.rank == node.rank:
            value = 0
        elif self.rank // 2 == node.rank // 2:
            value = 0.6
        else:
            value = 6
        self.next_nodes.append((node, value))
        node.in_degree += 1
        if self.rank != node.rank:
            self.next_node = node
            node.prev_node = self

class Schedule:
    def __init__(self, num_ranks, num_chunks, num_mbs):
        self.num_ranks = num_ranks
        self.num_mbs = num_mbs
        self.num_chunks = num_chunks
        self.nodes = []

        for rank in range(num_ranks):
            rank_tasks = []
            for mb in range(num_mbs):
                mb_tasks = []
                for chunk in range(num_chunks):
                    chunk_tasks = []
                    chunk_tasks.append(Node(rank, mb, chunk, 'F'))
                    chunk_tasks.append(Node(rank, mb, chunk, 'B'))
                    chunk_tasks.append(Node(rank, mb, chunk, 'W'))
                    mb_tasks.append(chunk_tasks)
                rank_tasks.append(mb_tasks)
            self.nodes.append(rank_tasks)
        print(len(self.nodes), len(self.nodes[0]), len(self.nodes[0][0]), len(self.nodes[0][0][0]))

        for mb in range(num_mbs):
            for rank in range(num_ranks):
                for chunk in range(num_chunks):
                    if rank + 1 < num_ranks:
                        node = self.nodes[rank][mb][chunk][0]
                        next_node = self.nodes[rank+1][mb][chunk][0]
                        node.add_next_node(next_node)
                    elif chunk + 1 < num_chunks:
                        node = self.nodes[rank][mb][chunk][0]
                        next_node = self.nodes[0][mb][chunk+1][0]
                        node.add_next_node(next_node)
                    
                    if rank - 1 >= 0:
                        node = self.nodes[rank][mb][chunk][1]
                        next_node = self.nodes[rank-1][mb][chunk][1]
                        node.add_next_node(next_node)
                    elif chunk - 1 >= 0:
                        node = self.nodes[rank][mb][chunk][1]
                        next_node = self.nodes[-1][mb][chunk-1][1]
                        node.add_next_node(next_node)

        
    def load_config(self, config):
        task_map = {'F':0, 'B':1, 'W':2}

        for rank in range(self.num_ranks):
            for idx in range(len(config[rank])):
                if idx > 0:
                    cfg1 = config[rank][idx-1]
                    cfg2 = config[rank][idx]
                    node = self.nodes[rank][cfg1[1]-1][cfg1[2]][task_map[cfg1[0]]]
                    next_node = self.nodes[rank][cfg2[1]-1][cfg2[2]][task_map[cfg2[0]]]
                    node.add_next_node(next_node)

    def topo_sort(self):
        q = queue.Queue()
        q.put(self.nodes[0][0][0][0])

        while not q.empty():
            node = q.get()
            node.end_time = node.end_time + node.exec_time

            for next_node, value in node.next_nodes:
                next_node.in_degree -= 1
                next_node.end_time = max(next_node.end_time, node.end_time + value)
                if next_node.in_degree == 0:
                    q.put(next_node)
        
    def export_schedule(self):
        node_list = []
        for rank in self.nodes:
            for mb in rank:
                for chunk in mb:
                    for node in chunk:
                        node_list.append(node)
        
        node_list.sort(key=lambda x: x.end_time)
        schedule = [[] for _ in range(self.num_ranks)]
        for node in node_list:                
            recv_peer_stage = node.prev_node.rank if node.prev_node else None
            send_peer_stage = node.next_node.rank if node.next_node else None
            schedule[node.rank].append({
                "type": node.task,
                "mb": node.mb,
                "chunk": node.chunk,
                "recv_peer_stage": recv_peer_stage,
                "send_peer_stage": send_peer_stage,
            })
            if node.next_node:
                if node.task == 'F':
                    schedule[node.rank].append({
                        "type": "SEND_FORWARD",
                        "mb": node.mb,
                        "chunk": node.chunk,
                        "comm_direction": "NEXT"
                    })
                    schedule[send_peer_stage].append({
                        "type": "RECV_FORWARD",
                        "mb": node.next_node.mb,
                        "chunk": node.next_node.chunk,
                        "comm_direction": "PREV"
                    })
                elif node.task == 'B':
                    schedule[node.rank].append({
                        "type": "SEND_BACKWARD",
                        "mb": node.mb,
                        "chunk": node.chunk,
                        "comm_direction": "PREV"
                    })
                    schedule[send_peer_stage].append({
                        "type": "RECV_BACKWARD",
                        "mb": node.next_node.mb,
                        "chunk": node.next_node.chunk,
                        "comm_direction": "NEXT"
                    })
        
        with open('schedule.json', 'w') as f:
            json.dump(schedule, f, indent=4)
        
    
    def print_log(self):
        # Emit Chrome Tracing JSON, each rank on a separate row via tid=rank
        events = []
        pid = 1

        for rank in range(self.num_ranks):
            for mb in range(self.num_mbs):
                for chunk in range(self.num_chunks):
                    for node in self.nodes[rank][mb][chunk]:
                        start_ts = node.end_time - node.exec_time
                        color_mapping = {
                            "F": "background_memory_dump",
                            "B": "good",
                            "W": "thread_state_iowait", 
                        }
                        chrome_cname = color_mapping[f"{node.task}"]
                        event = {
                            "name": f"{node.task}-{node.mb}-{node.chunk}",
                            "cname": chrome_cname,
                            "ph": "X",
                            "ts": start_ts * 1000,
                            "dur": node.exec_time * 1000,
                            "pid": pid,
                            "tid": node.rank,
                            "args": {
                                "rank": node.rank,
                                "mb": node.mb,
                                "chunk": node.chunk,
                                "task": node.task,
                            },
                        }
                        events.append(event)

        trace = {"traceEvents": events}
        with open('trace.json', 'w') as f:
            json.dump(trace, f, indent=4)

if __name__ == "__main__":
    schedule = Schedule(4, 2, 8)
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
    task_list = []
    for rank in range(4):
        temp_list = []
        for task in task_order[rank]:
            temp_list.append(task)
            if task[0] == 'B':
                temp_list.append(('W', task[1], task[2]))
        task_list.append(temp_list)

    schedule.load_config(task_list)
    schedule.topo_sort()
    schedule.print_log()
    schedule.export_schedule()