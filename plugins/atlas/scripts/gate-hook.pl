#!/usr/bin/env perl
# gate-hook.pl - PreToolUse hook. Blocks writes into a session's build/ folder until the readiness gate passes.
# Reads the hook JSON on stdin. Exit 0 = allow, exit 2 = block (message on stderr).
# Defense in depth only: the skills enforce the gate first, and the package step re-checks it.
use strict;
use warnings;
use FindBin;
use JSON::PP;

local $/;
my $raw = <STDIN>;
exit 0 unless defined $raw && length $raw;
my $in = eval { JSON::PP->new->decode($raw) };
exit 0 unless ref($in) eq 'HASH';

my $tool = $in->{tool_name} // '';
my $ti = $in->{tool_input} // {};
my @candidates;
if ($tool eq 'Write' || $tool eq 'Edit' || $tool eq 'NotebookEdit') {
    push @candidates, $ti->{file_path} // $ti->{path} // '';
} elsif ($tool eq 'Bash') {
    push @candidates, $ti->{command} // '';
} else {
    exit 0;
}

my %seen;
for my $c (@candidates) {
    next unless defined $c && length $c;
    (my $n = $c) =~ s{\\}{/}g;
    while ($n =~ m{((?:[A-Za-z]:)?[^\s"'`;|&<>]*?/zypheryon-dev-sessions/[^/\s"'`;|&<>]+)/build(?:/|\b)}ig) {
        my $session = $1;
        next if $seen{$session}++;
        # List-form open: no shell is invoked, so $session can never be interpreted as shell syntax.
        my $out = '';
        my $rc = 1;
        if (open(my $fh, '-|', 'perl', "$FindBin::Bin/zypheryon-session.pl", 'gate', $session)) {
            local $/;
            $out = <$fh> // '';
            close($fh);
            $rc = $? >> 8;
        }
        if ($rc != 0) {
            print STDERR "zypheryon-forge gate: this session is not ready, so writing into build/ is blocked.\n$out";
            print STDERR "Finish the interview and get the user's explicit approval of the design first.\n";
            exit 2;
        }
    }
}
exit 0;
