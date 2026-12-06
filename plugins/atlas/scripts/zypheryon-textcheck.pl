#!/usr/bin/env perl
# zypheryon-textcheck.pl - enforces the Zypheryon writing standards on generated prose (core Perl only).
#
# Usage: zypheryon-textcheck.pl <file.md|file.txt> ...
# Output: FILE <TAB> LINE <TAB> SEVERITY <TAB> RULE <TAB> MESSAGE, then a TEXTCHECK summary. Exit 1 if any E.
# Rules: no emojis, no em dashes, none of the banned filler phrases, no code fences in prose documents,
# no claim that the code works or was tested, hyphens and semicolons used sparingly.
use strict;
use warnings;
use utf8;

binmode(STDOUT, ':encoding(UTF-8)');
my @files = @ARGV;
unless (@files) { print STDERR "usage: zypheryon-textcheck.pl <file> ...\n"; exit 2; }

my @BANNED = (
    qr/\bI hope this helps\b/i, qr/\bhope (?:this|that) helps\b/i, qr/\blet me know if you have (?:any )?questions\b/i,
    qr/\bit(?:'s| is) worth noting\b/i, qr/\bworth noting\b/i, qr/\bplease (?:don'?t|do not) hesitate\b/i,
    qr/\b(?:don'?t|do not) hesitate to\b/i, qr/\bas (?:we )?discussed\b/i, qr/\bthank you for reaching out\b/i,
    qr/\bfeel free to (?:reach out|contact|ask)\b/i, qr/\bI trust (?:this|that)\b/i, qr/\bkindly\b/i,
    qr/\bat your earliest convenience\b/i, qr/\bI wanted to (?:reach out|touch base)\b/i, qr/\btouch base\b/i,
);
my $EMOJI = qr/[\x{1F000}-\x{1FAFF}\x{2600}-\x{27BF}\x{2B50}\x{2B55}\x{FE0F}]/;
my $CLAIM = qr/\b(?:has been tested|have been tested|fully tested|tested and (?:working|verified)|production[- ]ready|works as expected|will work as intended|is verified to work|guaranteed to work)\b/i;

my ($e, $w) = (0, 0);
for my $f (@files) {
    open(my $fh, '<:encoding(UTF-8)', $f) or do { print STDERR "WARNING: cannot read $f: $!\n"; next };
    my $n = 0;
    my ($words, $dashes, $semis) = (0, 0, 0);
    my $in_fence = 0;
    while (my $l = <$fh>) {
        $n++;
        chomp $l;
        my $emit = sub { my ($sev, $rule, $msg) = @_; print join("\t", $f, $n, $sev, $rule, $msg), "\n"; $sev eq 'E' ? $e++ : $w++; };
        if ($l =~ /^\s*```/) { $emit->('E', 'T05', 'code fence in a prose document (code lives only in script files)'); $in_fence = !$in_fence; next; }
        $emit->('E', 'T01', 'emoji') if $l =~ $EMOJI;
        $emit->('E', 'T02', 'em dash (use a comma, colon, parentheses or a new sentence)') if $l =~ /\x{2014}/;
        for my $re (@BANNED) { if ($l =~ $re) { $emit->('E', 'T03', "banned filler phrase: $&"); last; } }
        $emit->('E', 'T04', "claims the code works or was tested: $&") if $l =~ $CLAIM;
        $emit->('W', 'T06', 'en dash (use a hyphen or "to")') if $l =~ /\x{2013}/;
        $emit->('W', 'T07', 'non-ASCII punctuation (smart quotes or similar); use plain ASCII') if $l =~ /[\x{2018}\x{2019}\x{201C}\x{201D}\x{2026}]/;
        (my $plain = $l) =~ s/\|/ /g;
        $words += () = $plain =~ /\b\w+\b/g;
        $dashes += () = $l =~ /\s-\s/g;
        $semis += () = $l =~ /;/g;
    }
    close $fh;
    if ($words > 150) {
        my $dr = 1000 * $dashes / $words;
        my $sr = 1000 * $semis / $words;
        if ($dr > 8) { printf "%s\t0\tW\tT08\thyphens used as dashes %.1f per 1000 words; use them sparingly\n", $f, $dr; $w++; }
        if ($sr > 8) { printf "%s\t0\tW\tT09\tsemicolons %.1f per 1000 words; use them sparingly\n", $f, $sr; $w++; }
    }
}
printf "TEXTCHECK files=%d E=%d W=%d\n", scalar(@files), $e, $w;
exit($e ? 1 : 0);
