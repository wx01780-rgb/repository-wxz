# E1.1-A 配对与字段字典

## 键和存储

- uid 是负载与窗口，sid 加原派发序号，bid 再加历史候选号。job 为业务，node 为业务内节点，core 为核心。编号与原引擎一致，均从 0 起。动作按 job-node-core 写出。sample 为发现或内部复核。step 是派发序号，t 是仿真秒，非计算耗时。轨迹 base 与 edit 分别表示基准和替代。
- 每窗共享 BASE，按 uid 从 sample_manifest 找到 sid 和 bid。event_trace_index 每块一行，含行数、压缩字节及 SHA-256。每条轨迹另附同名 JSON 记录摘要和块元数据。小端 uint32 列数与行数后接按列排列的 float64 位模式，整块 zlib。替代轨迹与基准重合的行区间按位异或，多余行保留原位。用 archive.unpack 还原，勿把存储值当作差值。
- expand 输出成对宽表，键为 uid、sid、bid 加业务、节点或边。后缀 base、edit 和前缀 d_ 对应两侧值和替代减基准。类别、标识差仅供比对。缺失代表不适用。时间单位秒、能量焦耳、数据量 MB。业务成本按 M0.2 统一权重。
- node_pairs 按 job、node 对齐。ready 取源到达或最大前驱完成，dispatch 为派发，input 为最晚收包，start、finish 为计算，queue 为 start − input，cpu 和 tx 分别为计算与通信能耗。tail_before 保留上一条预约的完成时刻，空置时可早于 t。count_before 只计未释放预约。previous 是同行表中上一预约的零起始行号，−1 表示无。展开时导出 prior_job、prior_node、device、预约后 tail 和 count、ready_wait、input_time、计算与回传、最大前驱及输入边。并列最大值全部列出。
- edge_pairs 再加 parent。sender、receiver 为设备编号，mb 为包大小，send、receive 与 energy 为发送、接收和包能耗。parent 为 −1 表示源上传，node 为 −1 表示返回。max_parent 指决定就绪的前驱，max_input 指决定输入的包，二者含义不同。CPU 与逐包通信分别加总，禁止再加一次节点 tx。
- business_pairs 按 job 对齐。arrival、completion、deadline 为到达、回传完成与绝对期限，D 为相对期限，p 优先级，kind 类型，T、E、U、J 为响应、总能耗、归一化超期和业务成本。cT、cE、cU 已带权。
- event_trace 压缩块存 WAIT 的 t、next、active 和 reward。展开时并入节点派发和完成、业务到达与回传，按仿真时间和 FINISH、BACK、ARRIVE、DISPATCH、WAIT 生成规范化事件表。同类同刻以业务与节点或实际派发顺序确定。主键再加 trajectory 和单调 event。until 是该记录的终点。此序号用于复核，不替代引擎内部序号。原始顺序由 replay_audit 的时钟、奖励、任务和链路摘要核对。

## 诊断表

- A1 中 q0/q1 分别是两动作所选核，尾部数字 0/1 表示基准/替代。xor 是集合对称差大小，按就绪节点、合法核心和两者组合分别计算。direct_nodes 为其他业务的直接排队标记数，direct_ready 限原来已就绪，later_blocks 另计较长排队侧前序派发晚于干预的节点。first_step 按后续派发对齐，比较时刻或动作，first_action_step 只比较动作。rel_t、action_t 为至相应分歧的仿真时间。没有分歧时留空。moved / matched 只比较两轨迹均在之后派发的同一节点。other_d 开头的数据按其他业务全部节点分段汇总，不等于一条路径的总延迟。prefix_delta 记录未变化前缀。
- A2 标记汇合点最大前驱集合改变、唯一赢家切换、吸收与传递。blocker_paths 从直接等待标记回溯，slower 指排队较长一侧，trace 是节点链。strict 为等量多节点传播，mixed 为同向但条件未齐，sink_only 不跨边，unresolved 缺少足够证据。strict 和 path 标记按分支去重，后者含 mixed。
- A3 数据按分支、业务角色、到达、超期状态、类型、期限和优先级分组。target 指替代业务，source 仅在原业务不同于目标时出现，third 为余者。never、enter、exit、both 对应均未超期、跨入、跨出、均超期。n 和 affected 计业务数。dT/dE/dU 不带权，cT/cE/cU 带权，absT/absE/absU 为逐业务带权绝对值之和，absJ 为逐业务总差绝对值之和。deadline_stats 的 sum_ 是原始合计，其他成本是按所有分支归一后的窗口均值，share 以同角色绝对总差为分母，cross 顺序为到达/超期/类型/优先级/D。
- A4 的 gain = −deltaJ，mean_gain 再除业务数。source_only 已包含于 other，displaced 标记原业务不同。abs_reordered 标记相对顺序逆转或后续换核且排除直接标记业务。abs_order_only_arrived 为其中已到达部分。时间列 T、E、U 均已带权，dJ 为三项之和。100ms、500ms、1s、2s 与 end 均从同一决策起算。case 表将代表分支和严格路径联到对应业务、节点和边。
- A5 为字段时点、来源、单位、复杂度、可用次数与风险。Q 核心数，R 就绪节点数，d 为最大入度，V、E 是 DAG 节点数和边数，A 是活跃业务数。成本为计算量级估计，无在线时延承诺。eligible_online 指可由允许的信息构造，future_truth 只标记禁止在线输入的诊断字段。visibility_states 中 G_var 仅比较替代动作。coverage 是历史搜索对当时可替代动作的覆盖。
- window_stats、intervals 与 strata 按窗口等权，n_ 是次数，rate_ 是分支比例，share_ 是先在窗口内汇总绝对变化后计算的占比。惩罚分母为三项绝对值之和。valid_B 是有效重抽次数。by 和 value 是分层轴和值。branch_distribution 为原始分支描述统计。top1、top5 按窗口绝对收益从大到小取向上取整的前 1%、5%。日志与失败表仅记录本次执行，失败表无数据行表示没有失败分支。
