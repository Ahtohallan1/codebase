#!/bin/bash

# Runs the "345M" parameter model

export CUDA_DEVICE_MAX_CONNECTIONS=32

GPUS_PER_NODE=8
# Change for multinode config
MASTER_ADDR=10.119.1.227
MASTER_PORT=6000
NNODES=4
NODE_RANK=$2
WORLD_SIZE=$(($GPUS_PER_NODE*$NNODES))

VOCAB_FILE=/data/wangxuezhu/Megatron-LM/dataset/vocab/gpt2-vocab.json #<Specify path to file>/gpt2-vocab.json
MERGE_FILE=/data/wangxuezhu/Megatron-LM/dataset/vocab/gpt2-merges.txt  #<Specify path to file>/gpt2-merges.txt
DATA_PATH=/data/wangxuezhu/Megatron-LM/dataset/my-gpt2_text_document #<Specify path and file prefix>_text_document
VOCAB_SIZE=151936

DISTRIBUTED_ARGS="
    --nproc_per_node $GPUS_PER_NODE \
    --nnodes $NNODES \
    --node_rank $NODE_RANK \
    --master_addr $MASTER_ADDR \
    --master_port $MASTER_PORT
"

GPT_ARGS="
    --tensor-model-parallel-size 8 \
    --pipeline-model-parallel-size 4 \
    --num-layers-per-virtual-pipeline-stage 2 \
    --group-query-attention \
    --num-query-groups 8 \
    --sequence-parallel \
    --num-layers 32 \
    --hidden-size 4096 \
    --ffn-hidden-size 1536 \
    --num-experts 128 \
    --moe-router-topk 8 \
    --num-attention-heads 64 \
    --seq-length $1 \
    --use-distributed-optimizer \
    --max-position-embeddings 40960 \
    --micro-batch-size 1 \
    --global-batch-size 8 \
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
    --layer-config 2 2 2 2 2 2 2 2 \
    --no-create-attention-mask-in-dataloader \
    --use-flash-attn \
    --use-mcore-models
"

torchrun $DISTRIBUTED_ARGS pretrain_gpt.py \
    $GPT_ARGS \
    $DATA_ARGS \
    $OUTPUT_ARGS \
    $options \
    --distributed-backend nccl \
