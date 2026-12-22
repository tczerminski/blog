+++
authors = ["Tomasz Czermiński"]
title = "Gregoreo, part 11: Raft on a log that is never cut back"
date = "2027-02-15T09:00:00+01:00"
description = "Part 11 of gregoreo: replicating the write-ahead log with Raft while keeping one append-only file per node, what happens to a record the cluster did not accept, and what Prometheus and vmagent do when a follower redirects them to the leader."
tags = [
    "databases",
    "raft",
    "replication",
    "monitoring",
    "python",
]
categories = [
]
series = ["gregoreo"]
aliases = []
draft = false
+++

<!--
DRAFT, written 2026-12-22 from the accepted design. Raft is not built yet.

Publishing condition: Raft is merged in gregoreo and every statement below has
been checked against the code and its ADR. Only the date holds the post back:
the first deploy after it publishes the post, finished or not. So move the
date if the branch is not done by then. It is the next free Monday after
part 10.

Measured already (2026-12-22, stub servers in containers, Prometheus
v3.17.0 and vmagent v1.158.0): both follow a 307 on remote write to another
host name, 13 of 13 and 40 of 40 batches reached the leader once; both drop
the Authorization header on the way; on 429 Prometheus dropped the batch and
vmagent retried it. Not checked: a change of leader in mid-stream.

Design only, to confirm in code: RecordRejected (a proposed name), the
global id and its index, the commit boundary in every record, compaction
only of wholly committed segments, a follower that recomputes decisions, the
replica's name in the segment header, standalone and replicated behind one
port, notifications from the leader's node.

To add from the finished branch:
- the opening number (for example: crashes injected, records rejected, and
  that every node's global log came out the same);
- a chart: syncs and WAL bytes per sample, standalone against three nodes;
- the time without a leader after a kill, as senders see it;
- real LSNs and ids in the figure, in place of the schematic one;
- links to the ADR and to the simulation tests;
- a link from the series page (content/gregoreo.md), which says ten parts.
-->

A leader writes a sample to its log, syncs it and loses power before any
other node has heard of it. The other two elect a new leader, which writes
a different record in the same place. When the first node comes back, Raft
says its record has to go, and implementations usually cut the end off the
log file.

gregoreo's log is only ever appended to. Alerts are explained by pointing
at positions in it, so a position that held one fact on Monday and another
on Tuesday would make an old explanation wrong. The rejected record stays
in the file, and the node writes a new fact, `RecordRejected`, that says
it doesn't count. (The terms are on [the series page](/gregoreo/).)

## One file, two logs

A replicated database has facts the whole cluster agrees on: a sample was
stored, a check fired. gregoreo calls them global. Other facts are true of
one node only, such as the vote it gave in an election or a segment it
compacted. Those are local.

Both kinds go into one file per node. With two files a rejection and the
record that replaces it would need two syncs, and a power cut between them
could leave either one alone on the disk. In one file they are a single
write with a single sync.

Local facts have a price. gregoreo identifies a fact by its LSN, a byte
offset, and once each node adds facts of its own, the same sample sits at
a different offset on each of them. So a global fact also carries an id
that is the same everywhere. A fact that was caused by an earlier one
names it by that id, and each node looks up the offset in an index it can
rebuild from its log at any time.

## A record that lost its place

![Three nodes' log files, drawn as rows of records. Node A leads and writes global record 7, then loses power. Node B stands for election, and B and C each write a vote, a local fact. As the new leader B writes its own global record 7 and C copies it. Node A comes back as a follower and appends RecordRejected, a local fact naming its first record 7, and then B's record 7. The files differ, and reading the global records that count gives 5, 6, 7 on every node](/images/gregoreo-11/rejected-record.svg)

The sender loses nothing here. Node A never answered the request, since an
answer waits until a majority has the record, and an unanswered batch is
sent again. The new leader takes it as any other batch.

What matters is when `RecordRejected` may be written. A leader that waits
too long for its followers doesn't know whether they have the record; the
answer may have been lost on the way back. If it marked the record as
rejected after a timeout, it could reject something the cluster had
accepted. The fact is written only when a newer leader sends another
record with the same id.

An early version of the design held local facts back while a global record
waited for its majority, which would have kept the end of the file easy to
reason about. It would also have blocked elections. A vote has to be on
disk before it is given, and the moment votes are needed is the moment a
record is stuck waiting for a leader that is gone.

## How far a reader may read

Reads come from a separate process that follows the log file, and it must
not show a record the cluster may still reject. Every record therefore
carries the id of the last one known to be committed, and readers stop
there. They run one record behind, which for a scrape every few seconds is
a delay of a few seconds on the last sample.

Compaction uses the same boundary. It rewrites a closed segment into
columns and deletes the original, so it takes only segments whose every
record is committed. A committed record can't be rejected in Raft. Should
a leader ever ask for one to be replaced, the node stops and reports it.

## What a sender sees

A follower doesn't write. It answers a remote write request with a 307 and
the leader's address, and only during an election, when there is no
address to give, with a 503.

Whether agents honour a 307 on a POST was worth checking before relying on
it. I put stub servers behind Prometheus 3.17.0 and vmagent 1.158.0: both
followed the redirect to another host, and each batch reached the leader
exactly once, 13 of 13 and 40 of 40. Both also dropped the `Authorization`
header on the way, so a cluster behind authentication needs its senders
pointed at the leader some other way.

My first idea was a 429 with the leader's address in it. Prometheus drops
a batch on 429 unless `retry_on_http_429` is set, so that would have lost
samples with every change of leader.

## When most of the cluster is gone

A node that can't reach a majority refuses writes, even when it is the
last one running. No samples are stored and no new alerts fire until the
others are back. For an alerting system that is an uncomfortable choice.
The alternative is two nodes that each keep going, each with its own
history of what fired, and gregoreo exists to give one answer to that
question. Something outside the cluster has to watch for the refusal.

Raft is optional. With no other members configured, a node commits a
record with its own sync, in the same file format. The list of members
decides this. A node of three that has lost sight of the other two is
still one of three, and keeps refusing.
