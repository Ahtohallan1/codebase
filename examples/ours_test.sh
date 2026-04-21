#!/bin/bash

export CUDA_DEVICE_MAX_CONNECTIONS=32

GPUS_PER_NODE=8
# Change for multinode config
NNODES=4
NODE_RANK=$2
WORLD_SIZE=$(($GPUS_PER_NODE*$NNODES))

VOCAB_FILE=dataset/vocab/gpt2-vocab.json #<Specify path to file>/gpt2-vocab.json
MERGE_FILE=dataset/vocab/gpt2-merges.txt  #<Specify path to file>/gpt2-merges.txt
DATA_PATH=dataset/my-gpt2_text_document #<Specify path and file prefix>_text_document
VOCAB_SIZE=151936

DISTRIBUTED_ARGS="
    --nproc_per_node $GPUS_PER_NODE \
    --nnodes $NNODES \
    --node_rank $NODE_RANK \
    --master_addr $MASTER_ADDR \
    --master_port $MASTER_PORT
"

GPT_ARGS="
    --tensor-model-parallel-size 2 \
    --pipeline-model-parallel-size 4 \
    --num-layers-per-virtual-pipeline-stage 5 \
    --group-query-attention \
    --num-query-groups 8 \
    --sequence-parallel \
    --num-layers 32 \
    --hidden-size 4096 \
    --ffn-hidden-size 14336 \
    --num-attention-heads 32 \
    --seq-length $1 \
    --use-distributed-optimizer \
    --max-position-embeddings 8192 \
    --micro-batch-size 1 \
    --global-batch-size 32 \
    --lr 0.00015 \
    --train-iters 10 \
    --lr-decay-iters 320 \
    --lr-decay-style cosine \
    --min-lr 1.0e-5 \
    --weight-decay 1e-2 \
    --lr-warmup-fraction .01 \
    --clip-grad 1.0 \
    --fp16 \
    --attention-softmax-in-fp32 \
    --swiglu \
"

DATA_ARGS="
    --data-path $DATA_PATH \
    --vocab-file $VOCAB_FILE \
    --merge-file $MERGE_FILE \
    --vocab-size $VOCAB_SIZE \
    --split 949,50,1
"

OUTPUT_ARGS="
    --log-interval 20 \
    --save-interval 10000 \
    --eval-interval 1000 \
    --eval-iters 1
"

options=" \
    --untie-embeddings-and-output-weights \
    --enable-zb-runtime \
    --no-pre-communication-optimization \
    --enable-optimizer-post-validation \
    --transformer-impl local \
    --my-schedule our_mb8 \
    --layer-config 4 4 4 5 4 5 4 2 \
    --no-create-attention-mask-in-dataloader \
    --use-flash-attn \
    --use-legacy-models
"

torchrun $DISTRIBUTED_ARGS pretrain_gpt.py \
    $GPT_ARGS \
    $DATA_ARGS \
    $OUTPUT_ARGS \
    $options \
    --distributed-backend nccl \
