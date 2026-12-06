#!/usr/bin/env perl
# zypheryon-selfcheck.pl - checks SuiteScript files against the Zypheryon conventions (core Perl only).
#
# Usage: zypheryon-selfcheck.pl [--rules selfcheck-rules.tsv] [--quiet] <file.js|dir> ...
# Directories are searched recursively for *.js and *.html (browser JS and HTML get only the text rules). Output is one tab-separated line per finding:
#   FILE <TAB> RULE <TAB> SEVERITY <TAB> COUNT <TAB> MESSAGE
# followed by a SELFCHECK summary line. Severity: E blocks handoff, W needs a fix or a stated
# reason, I is informational. Exit code: 1 when any E exists, otherwise 0.
# Only run this on files the plugin generated or changed; legacy files fail many rules by design.
use strict;
use warnings;
use utf8;
use FindBin;
use File::Find;
use File::Basename qw(basename);

binmode(STDOUT, ':encoding(UTF-8)');
binmode(STDERR, ':encoding(UTF-8)');

my $rules_file = "$FindBin::Bin/selfcheck-rules.tsv";
my $quiet = 0;
my @targets;
while (@ARGV) {
    my $a = shift @ARGV;
    if ($a eq '--rules') { $rules_file = shift @ARGV; }
    elsif ($a eq '--quiet') { $quiet = 1; }
    else { push @targets, $a; }
}
unless (@targets) { print STDERR "usage: zypheryon-selfcheck.pl [--rules file] [--quiet] <file.js|dir> ...\n"; exit 2; }

# ---- rules table ----
open(my $rf, '<:encoding(UTF-8)', $rules_file) or do { print STDERR "ERROR: cannot read rules $rules_file: $!\n"; exit 2; };
my @rules;
while (my $l = <$rf>) {
    chomp $l; $l =~ s/\r$//;
    next unless length $l;
    my ($id, $sev, $scope, $strip, $fl, $pol, $when, $pat, $msg) = split(/\t/, $l, 9);
    my $mods = '';
    $mods .= $_ for grep { index($fl, $_) >= 0 } qw(m s i);
    my $re = eval { qr/(?$mods:$pat)/ };
    die "bad regex for rule $id: $@" unless $re;
    my $wre = length($when // '') ? qr/$when/ : undef;
    push @rules, { id => $id, sev => $sev, scope => $scope, strip => $strip, pol => $pol, re => $re, when => $wre, msg => $msg };
}
close $rf;

my %PREFIX = (ue => 'UserEventScript', cs => 'ClientScript', mr => 'MapReduceScript', sl => 'Suitelet',
              rl => 'Restlet', ss => 'ScheduledScript', wfa => 'WorkflowActionScript', pl => 'Portlet', mu => 'MassUpdateScript');
my %ENTRY = (
    UserEventScript => [qw(beforeLoad beforeSubmit afterSubmit)],
    ClientScript => [qw(pageInit fieldChanged postSourcing sublistChanged lineInit validateField validateLine validateInsert validateDelete saveRecord)],
    MapReduceScript => [qw(getInputData map reduce summarize)],
    Suitelet => [qw(onRequest)],
    Restlet => [qw(get post put delete)],
    ScheduledScript => [qw(execute)],
    WorkflowActionScript => [qw(onAction)],
    Portlet => [qw(render)],
    MassUpdateScript => [qw(each)],
);

sub strip_comments {
    my ($t) = @_;
    $t =~ s{/\*.*?\*/}{ my $n = ($& =~ tr/\n//); "\n" x $n }gse;
    $t =~ s{(?<![:'"\\])//.*$}{}gm;
    return $t;
}
sub strip_strings {
    my ($t) = @_;
    $t =~ s{'(?:[^'\\\n]|\\.)*'}{''}g;
    $t =~ s{"(?:[^"\\\n]|\\.)*"}{""}g;
    return $t;
}

# Body text of a function defined as const/let/function/property, found by brace matching.
sub find_body {
    my ($code, $name) = @_;
    my @pats = (
        qr/\b(?:const|let|var)\s+\Q$name\E\s*=\s*(?:async\s*)?(?:function\s*)?\(?[^)=]*\)?\s*(?:=>)?\s*\{/,
        qr/\bfunction\s+\Q$name\E\s*\([^)]*\)\s*\{/,
        qr/(?<![\w.])\Q$name\E\s*:\s*(?:async\s*)?(?:function\s*)?\([^)]*\)\s*(?:=>)?\s*\{/,
    );
    for my $p (@pats) {
        if ($code =~ $p) {
            my $i = $+[0];
            my ($depth, $j, $len) = (1, $i, length $code);
            while ($j < $len && $depth) {
                my $c = substr($code, $j, 1);
                $depth++ if $c eq '{';
                $depth-- if $c eq '}';
                $j++;
            }
            return substr($code, $i, $j - $i - 1);
        }
    }
    return undef;
}

# Conventions 6.1: try/catch only where a failure has a consequence a catch handles.
sub needs_try {
    my ($st, $ep, $body) = @_;
    return ($ep eq 'summarize' ? 0 : 1) if $st eq 'MapReduceScript';
    return 1 if $st eq 'Restlet' || $st eq 'ScheduledScript' || $st eq 'WorkflowActionScript';
    if ($st eq 'UserEventScript') {
        return 0 unless $ep eq 'afterSubmit';
        return $body =~ /\brecord\s*\.\s*(?:create|load|copy|transform|delete)\s*\(|\bsubmitFields\s*\(|\.save\s*\(/ ? 1 : 0;
    }
    if ($st eq 'Suitelet') {
        return $body =~ /\bmethod\s*={2,3}\s*['"]POST['"]|\bhttps\s*\.\s*\w+\s*\(/ ? 1 : 0;
    }
    if ($st eq 'ClientScript') {
        return $body =~ /\bhttps\s*\.\s*\w+\s*\(|getSavedSearchData\s*\(|\bquery\s*\.\s*runSuiteQL\s*\(/ ? 1 : 0;
    }
    return 0;
}

# Bodies of every catch block, found by brace matching.
sub catch_bodies {
    my ($code) = @_;
    my @bodies;
    while ($code =~ /\bcatch\s*(?:\(\s*\w*\s*\))?\s*\{/g) {
        my $i = $+[0];
        my ($depth, $j, $len) = (1, $i, length $code);
        while ($j < $len && $depth) {
            my $c = substr($code, $j, 1);
            $depth++ if $c eq '{';
            $depth-- if $c eq '}';
            $j++;
        }
        push @bodies, substr($code, $i, $j - $i - 1);
        pos($code) = $i;
    }
    return @bodies;
}

sub logic_checks {
    my ($path, $raw, $code, $st) = @_;
    my @out;
    my $fn = basename($path);
    # Conventions 6.1, 11.2 and decision 19: a catch logs with log.error or rethrows; never swallow silently.
    my $swallowed = grep { $_ !~ /\blog\.(?:error|emergency)\s*\(|\bthrow\b|\bdialog\.|\bmessage\.create\s*\(|\breject\s*\(/ } catch_bodies($code);
    push @out, ['L09', ($st && $st eq 'ClientScript' ? 'W' : 'E'), $swallowed, "catch block swallows the error: no log.error and no rethrow (conventions 6.1, decision 19)"] if $swallowed;
    if ($st && $fn =~ /^zy_([a-z]+)_/ && exists $PREFIX{$1} && $PREFIX{$1} ne $st) {
        push @out, ['L05', 'E', 1, "file prefix $1\_ does not match \@NScriptType $st"];
    }
    if ($st && $ENTRY{$st}) {
        for my $ep (@{ $ENTRY{$st} }) {
            my $b = find_body($code, $ep);
            if (defined $b && $b =~ /\S/ && $b !~ /\btry\s*\{/ && needs_try($st, $ep, $b)) {
                push @out, ['L01', 'W', 1, "entry point $ep has no try/catch (conventions 6.1)"];
            }
        }
        for my $ep (@{ $ENTRY{$st} }) {
            if (defined find_body($code, $ep) && $code !~ /return\s*\{[^}]*\b\Q$ep\E\b/) {
                push @out, ['L06', 'E', 1, "entry point $ep is defined but not returned"];
            }
        }
    }
    if ($code =~ /\bdefine\s*\(\s*\[(.*?)\]\s*,\s*(?:\/\*[\s\S]*?\*\/\s*)?(?:function\s*)?\(([^)]*)\)/s) {
        my ($deps_s, $args_s, $after) = ($1, $2, substr($code, $+[0]));
        my @deps = grep { length } map { s/^\s+|\s+$//gr =~ s/^['"]|['"]$//gr } split(/,/, $deps_s);
        my @args = grep { length } map { s/^\s+|\s+$//gr } split(/,/, $args_s);
        for my $i (0 .. $#args) {
            next unless $i <= $#deps;
            my $a = $args[$i];
            push @out, ['L02', 'W', 1, "unused import $a ($deps[$i])"] unless $after =~ /(?<![\w\$.])\Q$a\E(?![\w\$])/;
        }
        my @kinds = map { /^N\// ? 0 : (/zy_common_functions/ ? 1 : 2) } @deps;
        my @sorted = sort { $a <=> $b } @kinds;
        push @out, ['L03', 'W', 1, 'import order is not N/ modules, then common library, then local'] if "@kinds" ne "@sorted";
    }
    my $comments = join("\n", $raw =~ m{/\*[\s\S]*?\*/}g);
    my %used;
    $used{$_} = 1 for $code =~ /getParameter\s*\(\s*\{\s*name\s*:\s*['"](custscript_\w+)['"]/g;
    $used{$_} = 1 for $code =~ /\b(?:PARAM|SCRIPT_PARAM)_\w+\s*=\s*['"](custscript_\w+)['"]/g;
    if ($st) {
        my @undoc = sort grep { index($comments, $_) < 0 } keys %used;
        push @out, ['L04', 'W', scalar(@undoc), 'script parameters not documented in the header comment: ' . join(',', @undoc[0 .. ($#undoc > 3 ? 3 : $#undoc)])] if @undoc;
        push @out, ['L07', 'I', 1, scalar(keys %used) . ' parameters read without a getScriptParams() helper'] if keys(%used) >= 2 && $code !~ /getScriptParams/;
        if ($st eq 'MapReduceScript') {
            my $b = find_body($code, 'getInputData');
            push @out, ['L08', 'W', 1, 'getInputData calls getSavedSearchData without a log.audit row count'] if defined $b && $b =~ /getSavedSearchData/ && $b !~ /log\.audit/;
        }
    }
    return @out;
}

# ---- gather files ----
my @files;
for my $t (@targets) {
    if (-d $t) {
        find({ no_chdir => 1, wanted => sub { push @files, $File::Find::name if -f $_ && /\.(?:js|html)$/ } }, $t);
    } elsif (-f $t) {
        push @files, $t;
    } else {
        print STDERR "WARNING: not found, skipped: $t\n";
    }
}
@files = sort @files;
unless (@files) { print STDERR "ERROR: no .js files to check\n"; exit 2; }

my %tot = (E => 0, W => 0, I => 0);
for my $f (@files) {
    open(my $fh, '<:encoding(UTF-8)', $f) or do { print STDERR "WARNING: cannot read $f: $!\n"; next };
    local $/;
    my $t = <$fh>;
    close $fh;
    $t =~ s/\r\n/\n/g;
    my ($st) = $t =~ /\@NScriptType\s+(\w+)/;
    my $code = strip_comments($t);
    my $codens = strip_strings($code);
    my @found;
    # Browser JavaScript and HTML are not SuiteScript modules: only the rules that apply to any text run.
    my $browser = $f =~ /\.browser\.js$/ ? 1 : 0;
    my $html    = $f =~ /\.html$/ ? 1 : 0;
    my %BROWSER_OK = map { $_ => 1 } qw(H10 S03 K01 C01a C01b C02 C03 C04 C05 C09 DOM1 Q01 Q02 Q03a Q03b Q03c Q03d);
    my %HTML_OK    = map { $_ => 1 } qw(C01a C01b C02 C03 DOM1 UI1 Q02 Q03a Q03b Q03c);
    for my $r (@rules) {
        next if $browser && !$BROWSER_OK{ $r->{id} };
        next if $html && !$HTML_OK{ $r->{id} };
        next if !defined $st && $r->{id} =~ /^(?:H03|H05|H06a|H06b)$/;
        if ($r->{scope} ne '*') {
            next unless defined $st;
            next unless grep { $_ eq $st } split(/,/, $r->{scope});
        }
        my $text = $r->{strip} eq 'nostr' ? $codens : ($r->{strip} eq 'code' ? $code : $t);
        next if $r->{when} && $code !~ $r->{when};
        my $n = () = $text =~ /$r->{re}/g;
        if ($r->{pol} eq 'forbid') { push @found, [$r->{id}, $r->{sev}, $n, $r->{msg}] if $n; }
        else { push @found, [$r->{id}, $r->{sev}, 1, $r->{msg}] unless $n; }
    }
    push @found, logic_checks($f, $t, $code, $st) unless $browser || $html;
    for my $x (@found) {
        $tot{ $x->[1] }++;
        next if $quiet && $x->[1] eq 'I';
        print join("\t", $f, @$x), "\n";
    }
}
printf "SELFCHECK files=%d E=%d W=%d I=%d\n", scalar(@files), $tot{E}, $tot{W}, $tot{I};
exit($tot{E} ? 1 : 0);
