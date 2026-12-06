#!/usr/bin/env perl
# zypheryon-docx2txt.pl - read a Word .docx as plain text for the interview intake (core Perl only).
#
# Usage: zypheryon-docx2txt.pl <file.docx> [markup|accept|reject] [output.txt]
#   markup (default): tracked changes shown as {+inserted+} and {-deleted-}
#   accept: keep insertions, drop deletions;  reject: the reverse
# Output sections: BODY, then HEADER, FOOTER, FOOTNOTES, ENDNOTES and COMMENTS when they have text.
# Headings become '#' lines, list items '- ', table rows '| a | b |'. Embedded images are NOT read (a
# note says how many exist). Exit codes: 0 ok, 2 usage/missing file, 4 not a readable .docx.
use strict;
use warnings;
use utf8;
use IO::Uncompress::Unzip qw($UnzipError);

binmode(STDOUT, ':encoding(UTF-8)');
binmode(STDERR, ':encoding(UTF-8)');

my ($file, $mode, $outfile) = @ARGV;
$mode //= 'markup';
if (!defined $file || $mode !~ /^(?:markup|accept|reject)$/) {
    print STDERR "usage: zypheryon-docx2txt.pl <file.docx> [markup|accept|reject] [output.txt]\n";
    exit 2;
}
unless (-f $file) { print STDERR "ERROR: file not found: $file\n"; exit 2; }

# ---- read the parts we need ----
my %part;
my $media = 0;
{
    open(my $hdr, '<:raw', $file) or do { print STDERR "ERROR: cannot open $file: $!\n"; exit 4; };
    read($hdr, my $magic, 8);
    close $hdr;
    if (substr($magic, 0, 4) eq "\xD0\xCF\x11\xE0") {
        print STDERR "ERROR: this is an old .doc or a password-protected file, not a .docx. Save it as .docx first.\n";
        exit 4;
    }
    unless (substr($magic, 0, 2) eq 'PK') { print STDERR "ERROR: not a .docx (not a zip file)\n"; exit 4; }
    my $u = IO::Uncompress::Unzip->new($file) or do { print STDERR "ERROR: cannot read archive: $UnzipError\n"; exit 4; };
    my $status;
    for ($status = 1; $status > 0; $status = $u->nextStream()) {
        my $name = $u->getHeaderInfo()->{Name};
        if ($name =~ m{^word/(?:document|header\d*|footer\d*|footnotes|endnotes|comments)\.xml$}) {
            my ($data, $buf) = ('', '');
            while ($u->read($buf) > 0) { $data .= $buf; }
            utf8::decode($data);
            $part{$name} = $data;
        } elsif ($name =~ m{^word/media/.+}) {
            $media++;
        }
    }
}
unless (exists $part{'word/document.xml'}) {
    print STDERR "ERROR: no word/document.xml inside the file (not a normal .docx, or truncated)\n";
    exit 4;
}

sub decode_entities {
    my ($t) = @_;
    $t =~ s/&#x([0-9A-Fa-f]+);/chr(hex($1))/ge;
    $t =~ s/&#(\d+);/chr($1)/ge;
    $t =~ s/&lt;/</g; $t =~ s/&gt;/>/g; $t =~ s/&quot;/"/g; $t =~ s/&apos;/'/g; $t =~ s/&amp;/&/g;
    return $t;
}

sub attr {
    my ($attrs, $name) = @_;
    return $attrs =~ /\b\Q$name\E="([^"]*)"/ ? decode_entities($1) : undef;
}

my $markup_used = 0;

# Parse one WordprocessingML fragment into an array of output lines.
sub parse_xml {
    my ($xml) = @_;
    $xml =~ s/<\?.*?\?>//gs;
    $xml =~ s/<!--.*?-->//gs;

    my @lines;                 # finished lines at body level
    my @cont = (\@lines);      # container stack: body, then table cells
    my @tbl;                   # table stack: { rows => [], row => [] }
    my @pst;                   # paragraph stack: { text, style, ilvl, num, outline }
    my @track;                 # 'ins' or 'del'
    my ($in_t, $in_dt, $in_instr, $skip) = (0, 0, 0, 0);

    while ($xml =~ /<(\/?)([A-Za-z0-9]+:[A-Za-z0-9]+)((?:\s[^>]*?)?)(\/?)>|([^<]+)/gs) {
        my ($close, $tag, $attrs, $selfclose, $text) = ($1, $2, $3, $4, $5);
        if (defined $text) {
            next if $skip || !@pst;
            if ($in_t || $in_dt) {
                my $t = decode_entities($text);
                my $state = @track ? $track[-1] : '';
                if ($state eq 'del' && $mode eq 'accept') { next; }
                if ($state eq 'ins' && $mode eq 'reject') { next; }
                if ($mode eq 'markup' && $state) {
                    $markup_used = 1;
                    $t = $state eq 'ins' ? "{+$t+}" : "{-$t-}";
                }
                $pst[-1]{text} .= $t;
            }
            next;
        }
        $close = $close ? 1 : 0;
        $selfclose = $selfclose ? 1 : 0;

        if ($tag eq 'mc:Fallback') { $skip += $close ? -1 : 1 unless $selfclose; next; }
        next if $skip;

        if ($tag eq 'w:p') {
            if ($close) {
                my $p = pop @pst;
                next unless $p;
                my $t = $p->{text};
                $t =~ s/\+\}\{\+//g; $t =~ s/-\}\{-//g;
                if (length($t) && $t =~ /\S/) {
                    my $line = $t;
                    my $lvl = 0;
                    if (defined $p->{style} && $p->{style} =~ /^(?:Title)$/) { $lvl = 1; }
                    elsif (defined $p->{style} && $p->{style} =~ /^Heading\s?([1-9])$/i) { $lvl = $1; }
                    elsif (defined $p->{outline} && !defined $p->{style}) { $lvl = $p->{outline} + 1; }
                    if ($lvl) { $line = ('#' x $lvl) . ' ' . $t; }
                    elsif ($p->{num} || (defined $p->{style} && $p->{style} =~ /^List(?:Bullet|Number|Paragraph)/)) {
                        $line = ('  ' x ($p->{ilvl} // 0)) . '- ' . $t;
                    }
                    push @{ $cont[-1] }, $line;
                }
            } elsif (!$selfclose) {
                push @pst, { text => '', style => undef, ilvl => undef, num => 0, outline => undef };
            }
        }
        elsif ($tag eq 'w:pStyle' && @pst)    { $pst[-1]{style} = attr($attrs, 'w:val'); }
        elsif ($tag eq 'w:ilvl' && @pst)      { $pst[-1]{ilvl} = attr($attrs, 'w:val'); }
        elsif ($tag eq 'w:numId' && @pst)     { my $v = attr($attrs, 'w:val'); $pst[-1]{num} = 1 if defined $v && $v ne '0'; }
        elsif ($tag eq 'w:outlineLvl' && @pst){ my $v = attr($attrs, 'w:val'); $pst[-1]{outline} = $v if defined $v && $v =~ /^\d$/; }
        elsif ($tag eq 'w:t')        { $in_t = $close ? 0 : ($selfclose ? 0 : 1); }
        elsif ($tag eq 'w:delText')  { $in_dt = $close ? 0 : ($selfclose ? 0 : 1); }
        elsif ($tag eq 'w:instrText'){ $in_instr = $close ? 0 : 1; }
        elsif ($tag eq 'w:tab' && @pst && !$close)  { $pst[-1]{text} .= "\t"; }
        elsif ($tag eq 'w:br' && @pst && !$close)   { $pst[-1]{text} .= (defined attr($attrs, 'w:type') && attr($attrs, 'w:type') eq 'page') ? '' : "\n"; }
        elsif ($tag eq 'w:noBreakHyphen' && @pst && !$close) { $pst[-1]{text} .= '-'; }
        elsif ($tag eq 'w:footnoteReference' && @pst && !$close) { $pst[-1]{text} .= '[^' . (attr($attrs, 'w:id') // '?') . ']'; }
        elsif ($tag eq 'w:commentRangeStart' && @pst && !$close) { $pst[-1]{text} .= '[C' . (attr($attrs, 'w:id') // '?') . '>'; }
        elsif ($tag eq 'w:commentRangeEnd' && @pst && !$close)   { $pst[-1]{text} .= '<C' . (attr($attrs, 'w:id') // '?') . ']'; }
        elsif ($tag eq 'w:ins' || $tag eq 'w:moveTo')   { unless ($selfclose) { if ($close) { pop @track; } else { push @track, 'ins'; } } }
        elsif ($tag eq 'w:del' || $tag eq 'w:moveFrom') { unless ($selfclose) { if ($close) { pop @track; } else { push @track, 'del'; } } }
        elsif ($tag eq 'w:tbl') {
            if ($close) {
                my $t = pop @tbl;
                next unless $t;
                if (@tbl) {
                    my $inner = join('; ', map { join(', ', @$_) } @{ $t->{rows} });
                    push @{ $cont[-1] }, "[$inner]";
                } else {
                    push @{ $cont[-1] }, map { '| ' . join(' | ', @$_) . ' |' } @{ $t->{rows} };
                }
            } elsif (!$selfclose) {
                push @tbl, { rows => [], row => undef };
            }
        }
        elsif ($tag eq 'w:tr' && @tbl) {
            if ($close) { my $r = $tbl[-1]{row}; push @{ $tbl[-1]{rows} }, $r if $r; $tbl[-1]{row} = undef; }
            elsif (!$selfclose) { $tbl[-1]{row} = []; }
        }
        elsif ($tag eq 'w:tc' && @tbl) {
            if ($close) {
                my $c = pop @cont;
                my $txt = join(' / ', @$c);
                $txt =~ s/\n/ /g;
                $txt =~ s/\|/\\|/g;
                push @{ $tbl[-1]{row} }, $txt if $tbl[-1]{row};
            } elsif (!$selfclose) {
                push @cont, [];
            }
        }
    }
    return @lines;
}

my @body = parse_xml($part{'word/document.xml'});
my $out = '';
if (!grep { /\S/ } @body) {
    $out .= "WARNING: the body has no text. Strict OOXML or an image-only document produces this.\n";
}
$out .= "=== BODY ===\n" . join("\n", @body) . "\n";

for my $kind (['HEADER', 'header'], ['FOOTER', 'footer']) {
    my @names = sort grep { m{^word/$kind->[1]\d*\.xml$} } keys %part;
    my @txt;
    for my $n (@names) { push @txt, grep { /\S/ } parse_xml($part{$n}); }
    $out .= "\n=== $kind->[0] ===\n" . join("\n", @txt) . "\n" if @txt;
}

for my $kind (['FOOTNOTES', 'footnotes', 'footnote'], ['ENDNOTES', 'endnotes', 'endnote']) {
    my $xml = $part{"word/$kind->[1].xml"} or next;
    my @items;
    while ($xml =~ /<w:$kind->[2]\b([^>]*)>(.*?)<\/w:$kind->[2]>/gs) {
        my ($a, $inner) = ($1, $2);
        my $id = attr($a, 'w:id');
        next if !defined $id || $id <= 0;
        my $t = join(' / ', grep { /\S/ } parse_xml($inner));
        push @items, "[^$id] $t" if length $t;
    }
    $out .= "\n=== $kind->[0] ===\n" . join("\n", @items) . "\n" if @items;
}

if (my $cx = $part{'word/comments.xml'}) {
    my @items;
    while ($cx =~ /<w:comment\b([^>]*)>(.*?)<\/w:comment>/gs) {
        my ($a, $inner) = ($1, $2);
        my $id = attr($a, 'w:id') // '?';
        my $author = attr($a, 'w:author') // 'unknown';
        my $date = attr($a, 'w:date') // '';
        $date =~ s/T.*//;
        my $t = join(' / ', grep { /\S/ } parse_xml($inner));
        push @items, "[C$id] $author" . (length $date ? " ($date)" : '') . ": $t";
    }
    $out .= "\n=== COMMENTS ===\n" . join("\n", @items) . "\n" if @items;
}

$out .= "\nNOTE: this document contains $media embedded image file(s) that were NOT read (diagrams and screenshots need to be described by the user).\n" if $media;
$out .= "\nLEGEND: {+text+} inserted and {-text-} deleted (tracked changes); [Cn>...<Cn] text a comment is anchored to; [^n] footnote reference.\n" if $markup_used;

if (defined $outfile && length $outfile) {
    open(my $fh, '>:encoding(UTF-8)', $outfile) or do { print STDERR "ERROR: cannot write $outfile: $!\n"; exit 2; };
    print $fh $out;
    close $fh;
    print "OK wrote $outfile\n";
} else {
    print $out;
}
exit 0;
