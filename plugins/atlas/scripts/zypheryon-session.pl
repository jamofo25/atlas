#!/usr/bin/env perl
# zypheryon-session.pl - session state and the readiness gate (core Perl only).
#
# Usage:
#   zypheryon-session.pl init   <sessions_root> <client> <slug>   create <root>/<client>-<slug>/ (exit 3 if it exists)
#   zypheryon-session.pl status <session_dir>                     human-readable state
#   zypheryon-session.pl gate   <session_dir>                     exit 0 only when generation is allowed
#   zypheryon-session.pl approve <session_dir> <approver>         stamp design approval (only if the checklist is met)
#   zypheryon-session.pl list   <sessions_root>                   one line per session
#
# Files in a session folder: session.json (design data and open questions), readiness.json (the gate),
# interview-log.md (running decisions), inputs/ (extracted source text), build/ (generated files; writes are
# blocked by the plugin hook until the gate passes).
use strict;
use warnings;
use JSON::PP;

my $json = JSON::PP->new->utf8->pretty->canonical;
my @CHECK = (
    ['requirementsTestable',      'Every functional requirement is a testable statement'],
    ['scriptsNamed',              'Every script has a named type, trigger and one-sentence justification'],
    ['integrationsSpecified',     'Every integration has a named direction, trigger and payload owner (or none exist)'],
    ['objectsSpecified',          'Every custom record, field, list, parameter and deployment is fully specified'],
    ['rollbackAndFallbackDefined','Rollback and manual fallback are defined'],
    ['noUnresolvedQuestions',     'No unresolved questions remain'],
);

sub now_iso { my @t = gmtime(); return sprintf('%04d-%02d-%02dT%02d:%02d:%02dZ', $t[5] + 1900, $t[4] + 1, $t[3], $t[2], $t[1], $t[0]); }
sub slurp { my ($f) = @_; open(my $fh, '<:raw', $f) or return undef; local $/; my $t = <$fh>; close $fh; return $t; }
sub spit { my ($f, $t) = @_; open(my $fh, '>:raw', $f) or die "cannot write $f: $!\n"; print $fh $t; close $fh; }
sub load_json {
    my ($f) = @_;
    my $t = slurp($f);
    return (undef, "missing file $f") unless defined $t;
    my $d = eval { $json->decode($t) };
    return (undef, "$f is not valid JSON: " . ($@ =~ s/ at .*//sr)) if $@ || ref($d) ne 'HASH';
    return ($d, undef);
}
sub clean { my ($s) = @_; $s = lc($s // ''); $s =~ s/[^a-z0-9]+/-/g; $s =~ s/^-+|-+$//g; return $s; }

# Returns (ok, [problems], {session}, {readiness}).
sub evaluate {
    my ($dir) = @_;
    my @problems;
    my ($ses, $e1) = load_json("$dir/session.json");
    my ($rdy, $e2) = load_json("$dir/readiness.json");
    push @problems, $e1 if $e1;
    push @problems, $e2 if $e2;
    return (0, \@problems, $ses, $rdy) if @problems;
    my $c = $rdy->{checklist} // {};
    for my $item (@CHECK) {
        my ($key, $label) = @$item;
        my $x = $c->{$key};
        if (!ref($x) || !$x->{met} || (ref($x->{met}) && !${ $x->{met} })) { push @problems, "not met: $label"; next; }
        push @problems, "no evidence recorded for: $label" unless length($x->{evidence} // '');
    }
    my @open = grep { ($_->{status} // 'open') =~ /^open$/i } @{ $ses->{openQuestions} // [] };
    push @problems, scalar(@open) . ' open question(s) remain' . (@open ? ' (first: ' . ($open[0]{text} // '?') . '; owner: ' . ($open[0]{owner} // '?') . ')' : '') if @open;
    push @problems, 'design summary has not been shown to the user' unless $rdy->{designSummaryShown};
    push @problems, 'the user has not explicitly approved the design' unless $rdy->{designApproved} && length($rdy->{approvedAt} // '');
    push @problems, 'feature abbreviation is not set (3 to 8 lowercase letters or digits)' unless ($ses->{abbrev} // '') =~ /^[a-z0-9]{3,8}$/;
    push @problems, "nothing to build: no scripts or objects are recorded in session.json" unless @{ $ses->{scripts} // [] } || @{ $ses->{objects} // [] };
    return (scalar(@problems) ? 0 : 1, \@problems, $ses, $rdy);
}

my $cmd = shift @ARGV // '';

if ($cmd eq 'init') {
    my ($root, $client, $slug) = @ARGV;
    die "usage: zypheryon-session.pl init <sessions_root> <client> <slug>\n" unless defined $slug;
    ($client, $slug) = (clean($client), clean($slug));
    die "client and slug must contain letters or digits\n" unless length $client && length $slug;
    my $dir = "$root/$client-$slug";
    if (-d $dir) { print "EXISTS $dir\n"; exit 3; }
    require File::Path;
    File::Path::make_path("$dir/inputs");
    my %session = (
        schema => 1, client => $client, clientCode => "", slug => $slug, role => "", ticket => "", abbrev => "",
        createdAt => now_iso(), phase => 'intake', inputKind => '', sizeAssessment => '',
        requirements => [], scripts => [], objects => [], savedSearches => [], integrations => [],
        volume => {}, footprint => [], failureBehavior => [], rollback => { disableSteps => [], dataReversal => "", manualFallback => "", notify => [] },
        uatCases => [], existingScripts => [],
        openQuestions => [], decisions => [], rejectedAlternatives => [], assumptions => [], flags => [],
    );
    my %ready = (
        schema => 1,
        checklist => { map { $_->[0] => { met => JSON::PP::false, evidence => '' } } @CHECK },
        designSummaryShown => JSON::PP::false, designApproved => JSON::PP::false, approvedAt => '', approvedBy => '',
    );
    spit("$dir/session.json", $json->encode(\%session));
    spit("$dir/readiness.json", $json->encode(\%ready));
    spit("$dir/interview-log.md", "# Interview log: $client $slug\n\nStarted " . now_iso() . ".\n\n| Decision | Detail | Alternatives rejected |\n|---|---|---|\n");
    print "CREATED $dir\n";
    exit 0;
}
elsif ($cmd eq 'gate') {
    my $dir = shift @ARGV;
    die "usage: zypheryon-session.pl gate <session_dir>\n" unless defined $dir && -d $dir;
    my ($ok, $problems) = evaluate($dir);
    if ($ok) { print "GATE PASS: readiness checklist met and design approved\n"; exit 0; }
    print "GATE FAIL: no code, SDF XML or deployment content may be written yet\n";
    print "  - $_\n" for @$problems;
    exit 1;
}
elsif ($cmd eq 'approve') {
    my ($dir, $who) = @ARGV;
    die "usage: zypheryon-session.pl approve <session_dir> <approver>\n" unless defined $who && -d $dir;
    my ($rdy, $err) = load_json("$dir/readiness.json");
    die "$err\n" if $err;
    my @unmet = grep { !($rdy->{checklist}{ $_->[0] } && $rdy->{checklist}{ $_->[0] }{met} && length($rdy->{checklist}{ $_->[0] }{evidence} // '')) } @CHECK;
    if (@unmet) { print "REFUSED: checklist not fully met: " . join('; ', map { $_->[1] } @unmet) . "\n"; exit 1; }
    $rdy->{designSummaryShown} = JSON::PP::true;
    $rdy->{designApproved} = JSON::PP::true;
    $rdy->{approvedAt} = now_iso();
    $rdy->{approvedBy} = $who;
    spit("$dir/readiness.json", $json->encode($rdy));
    my ($ses) = load_json("$dir/session.json");
    if ($ses) { $ses->{phase} = 'ready'; spit("$dir/session.json", $json->encode($ses)); }
    require File::Path;
    File::Path::make_path("$dir/build");
    print "APPROVED by $who at $rdy->{approvedAt}\n";
    exit 0;
}
elsif ($cmd eq 'status') {
    my $dir = shift @ARGV;
    die "usage: zypheryon-session.pl status <session_dir>\n" unless defined $dir && -d $dir;
    my ($ok, $problems, $ses, $rdy) = evaluate($dir);
    unless ($ses && $rdy) { print "Session files are unreadable:\n  - $_\n" for @$problems; exit 1; }
    printf "Session: %s / %s   role: %s   phase: %s   ticket: %s\n", $ses->{client}, $ses->{slug}, $ses->{role} || '(not set)', $ses->{phase}, $ses->{ticket} || '(not set)';
    printf "Scripts: %d   Objects: %d   Saved searches: %d   Integrations: %d\n", scalar @{ $ses->{scripts} // [] }, scalar @{ $ses->{objects} // [] }, scalar @{ $ses->{savedSearches} // [] }, scalar @{ $ses->{integrations} // [] };
    print "Readiness checklist:\n";
    for my $item (@CHECK) {
        my $x = $rdy->{checklist}{ $item->[0] } // {};
        printf "  [%s] %s\n", ($x->{met} ? 'x' : ' '), $item->[1];
    }
    my @open = grep { ($_->{status} // 'open') =~ /^open$/i } @{ $ses->{openQuestions} // [] };
    printf "Open questions: %d\n", scalar @open;
    printf "  - %s (owner: %s)\n", $_->{text} // '?', $_->{owner} || 'unassigned' for @open;
    printf "Design approved: %s\n", $rdy->{designApproved} ? "yes ($rdy->{approvedAt})" : 'no';
    print $ok ? "Gate: PASS\n" : "Gate: FAIL\n";
    exit 0;
}
elsif ($cmd eq 'list') {
    my $root = shift @ARGV;
    die "usage: zypheryon-session.pl list <sessions_root>\n" unless defined $root;
    exit 0 unless -d $root;
    opendir(my $dh, $root) or exit 0;
    for my $d (sort grep { !/^\./ && -f "$root/$_/session.json" } readdir $dh) {
        my ($ses) = load_json("$root/$d/session.json");
        my $mtime = (stat("$root/$d/session.json"))[9];
        my @t = localtime($mtime);
        printf "%s\t%s\t%s\t%04d-%02d-%02d\n", $d, $ses ? $ses->{phase} : 'unreadable', $ses ? ($ses->{role} || '-') : '-', $t[5] + 1900, $t[4] + 1, $t[3];
    }
    exit 0;
}
else {
    die "usage: zypheryon-session.pl init|status|gate|approve|list ...\n";
}
