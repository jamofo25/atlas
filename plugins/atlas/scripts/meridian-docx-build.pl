#!/usr/bin/env perl
# meridian-docx-build.pl - builds an Meridian-branded .docx from a constrained Markdown spec (core Perl only).
#
# Usage: meridian-docx-build.pl <spec.md> <output.docx> [--branding <dir>]
#
# The branding folder holds the parts copied from the Meridian SDD template (styles, theme, header with the
# logo, footer with page numbers, numbering). This script writes only document.xml, the package
# plumbing and the document properties, so colors, fonts and layout always match the template.
#
# Spec format
#   Front matter between two '---' lines (key: value):
#     title, client, project, customization, problem, solution, impact, assumptions (items separated by " ;; "),
#     author, date, version
#     toc: no  leaves out the table of contents and its page breaks (for short documents)
#     coverrows: optional "Label | Value ;; Label | Value" list that replaces the default three cover rows
#       (Client Name, Project Name, Customization Name), for documents that are not client deliverables
#   Body blocks:
#     # H1   ## H2   ### H3          headings (write the numbers yourself, as the template does)
#     plain lines                    a paragraph (consecutive lines join; a blank line ends it)
#     - item / "  - item"            bullets, two spaces per nesting level (up to 3 levels)
#     1. item                        numbered list (restarts for each list)
#     | a | b |  then |---|---|      table; first row is the header; <br> inside a cell breaks the line
#     > text                         italic note paragraph
#     :::pagebreak                   page break
#   Inline: **bold**, *italic*. Backticks are stripped.
use strict;
use warnings;
use utf8;
use FindBin;
use File::Basename qw(dirname);
use Encode qw(encode);
use IO::Compress::Zip qw($ZipError :zip_method);

binmode(STDOUT, ':encoding(UTF-8)');
binmode(STDERR, ':encoding(UTF-8)');

my ($specfile, $outfile, @rest) = @ARGV;
my $branding = "$FindBin::Bin/../templates/branding";
while (@rest) { my $a = shift @rest; $branding = shift @rest if $a eq '--branding'; }
unless (defined $specfile && defined $outfile) { print STDERR "usage: meridian-docx-build.pl <spec.md> <output.docx> [--branding dir]\n"; exit 2; }
unless (-f $specfile) { print STDERR "ERROR: spec not found: $specfile\n"; exit 2; }
unless (-f "$branding/word/styles.xml") { print STDERR "ERROR: branding folder is incomplete: $branding\n"; exit 2; }

# ---------- read spec ----------
open(my $sf, '<:encoding(UTF-8)', $specfile) or do { print STDERR "ERROR: cannot read $specfile: $!\n"; exit 2; };
my @lines = <$sf>;
close $sf;
chomp @lines;
s/\r$// for @lines;

my %fm;
if (@lines && $lines[0] =~ /^---\s*$/) {
    shift @lines;
    while (@lines) {
        my $l = shift @lines;
        last if $l =~ /^---\s*$/;
        $fm{lc $1} = $2 if $l =~ /^([A-Za-z]+)\s*:\s*(.*)$/;
    }
}

sub esc { my ($s) = @_; $s =~ s/&/&amp;/g; $s =~ s/</&lt;/g; $s =~ s/>/&gt;/g; return $s; }

# Inline text => runs. $base is extra run properties (for example white bold in header cells).
sub runs {
    my ($text, $base, $sz) = @_;
    $base //= '';
    $text =~ s/`//g;
    my @out;
    my @parts = split(/(<br>|\*\*.+?\*\*|\*[^*\s][^*]*?\*)/, $text);
    for my $p (@parts) {
        next unless defined $p && length $p;
        if ($p eq '<br>') { push @out, '<w:r><w:br/></w:r>'; next; }
        my ($b, $i, $t) = (0, 0, $p);
        if ($p =~ /^\*\*(.+)\*\*$/s) { $b = 1; $t = $1; }
        elsif ($p =~ /^\*(.+)\*$/s)  { $i = 1; $t = $1; }
        my $rpr = $base . ($b ? '<w:b/><w:bCs/>' : '') . ($i ? '<w:i/><w:iCs/>' : '') . (defined $sz ? "<w:sz w:val=\"$sz\"/><w:szCs w:val=\"$sz\"/>" : '');
        push @out, '<w:r>' . (length $rpr ? "<w:rPr>$rpr</w:rPr>" : '') . '<w:t xml:space="preserve">' . esc($t) . '</w:t></w:r>';
    }
    return join('', @out);
}

# ---------- type rule ----------
# Meridian type: Calibri 11pt text, table header cells 11pt and other table cells 10pt (cell() above). The template's TOC styles use
# the Aptos theme font; make them Calibri 11pt too. Heading sizes and the TOC heading size stay as the template ships them.
sub meridian_type_styles {
    my ($x) = @_;
    my $cal = '<w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:eastAsia="Calibri" w:cs="Calibri"/>';
    $x =~ s{(<w:style [^>]*w:styleId="TOC[12]">.*?)<w:rFonts [^>]*/>(.*?)</w:style>}{
        my ($a, $b) = ($1, $2); $b =~ s{<w:sz w:val="\d+"/><w:szCs w:val="\d+"/>}{}; $b =~ s{</w:rPr>\z}{<w:sz w:val="22"/><w:szCs w:val="22"/></w:rPr>};
        $a . $cal . $b . '</w:style>' }gse;
    $x =~ s{(<w:style [^>]*w:styleId="TOCHeading">.*?)<w:rFonts [^>]*/>}{$1$cal}s;
    return $x;
}

# ---------- tables ----------
my $TBL_BORDERS = '<w:tblBorders><w:top w:val="single" w:sz="12" w:space="0" w:color="auto"/><w:left w:val="single" w:sz="12" w:space="0" w:color="auto"/><w:bottom w:val="single" w:sz="12" w:space="0" w:color="auto"/><w:right w:val="single" w:sz="12" w:space="0" w:color="auto"/><w:insideH w:val="single" w:sz="4" w:space="0" w:color="auto"/><w:insideV w:val="single" w:sz="4" w:space="0" w:color="auto"/></w:tblBorders>';
my $CELL_MAR = '<w:tcMar><w:top w:w="60" w:type="dxa"/><w:left w:w="100" w:type="dxa"/><w:bottom w:w="60" w:type="dxa"/><w:right w:w="100" w:type="dxa"/></w:tcMar>';
my $NAVY = '1F3864';
my $TEXT = '1A1A1A';
my $TOTAL = 9000;

sub cell {
    my ($w, $text, %o) = @_;
    my $tcpr = "<w:tcW w:w=\"$w\" w:type=\"dxa\"/>";
    $tcpr .= "<w:gridSpan w:val=\"$o{span}\"/>" if $o{span};
    $tcpr .= "<w:shd w:val=\"clear\" w:color=\"auto\" w:fill=\"$NAVY\"/>" if $o{navy};
    $tcpr .= '<w:tcBorders><w:top w:val="single" w:sz="4" w:space="0" w:color="auto"/><w:bottom w:val="single" w:sz="4" w:space="0" w:color="auto"/></w:tcBorders>' if $o{body};
    $tcpr .= $CELL_MAR;
    my $base = $o{navy} ? '<w:b/><w:bCs/><w:color w:val="FFFFFF"/>' : ($o{bold} ? "<w:b/><w:bCs/><w:color w:val=\"$TEXT\"/>" : "<w:color w:val=\"$TEXT\"/>");
    my @paras = split(/\n/, $text, -1);
    @paras = ('') unless @paras;
    my $ps = join('', map {
        '<w:p><w:pPr><w:spacing w:before="40" w:after="40"/></w:pPr>' . runs($_, $base, $o{navy} ? 22 : 20) . '</w:p>'
    } @paras);
    return "<w:tc><w:tcPr>$tcpr</w:tcPr>$ps</w:tc>";
}

sub table_xml {
    my ($rows) = @_;
    my $ncol = 0;
    for my $r (@$rows) { $ncol = @$r if @$r > $ncol; }
    return '' unless $ncol;
    # Column widths: every column gets at least room for its longest word (headers included, capped so a
    # long ID wraps instead of hogging the row); the rest is shared in proportion to the longest line.
    my (@maxline, @maxword);
    for my $i (0 .. $ncol - 1) { $maxline[$i] = 4; $maxword[$i] = 4; }
    for my $r (@$rows) {
        for my $i (0 .. $#$r) {
            for my $seg (split(/<br>/, $r->[$i])) {
                (my $s = $seg) =~ s/\*//g;
                $maxline[$i] = length $s if length $s > $maxline[$i];
                for my $word (split(/\s+/, $s)) { $maxword[$i] = length $word if length $word > $maxword[$i]; }
            }
        }
    }
    my (@min, @pref);
    for my $i (0 .. $ncol - 1) {
        my $mw = $maxword[$i] > 22 ? 22 : $maxword[$i];
        my $ml = $maxline[$i] > 60 ? 60 : $maxline[$i];
        $min[$i] = $mw * 100 + 220;
        $pref[$i] = $ml * 95 + 220;
        $pref[$i] = $min[$i] if $pref[$i] < $min[$i];
    }
    my ($smin, $spref) = (0, 0);
    $smin += $_ for @min; $spref += $_ for @pref;
    my @w;
    if ($spref <= $TOTAL) {
        @w = map { int($_ * $TOTAL / $spref) } @pref;
    } elsif ($smin >= $TOTAL) {
        @w = map { int($_ * $TOTAL / $smin) } @min;
    } else {
        my $extra = $TOTAL - $smin;
        my $room = $spref - $smin;
        @w = map { int($min[$_] + ($pref[$_] - $min[$_]) * $extra / $room) } 0 .. $ncol - 1;
    }
    my $diff = $TOTAL; $diff -= $_ for @w; $w[-1] += $diff;
    my $grid = join('', map { "<w:gridCol w:w=\"$_\"/>" } @w);
    my $xml = "<w:tbl><w:tblPr><w:tblW w:w=\"5000\" w:type=\"pct\"/>$TBL_BORDERS<w:tblCellMar><w:left w:w=\"10\" w:type=\"dxa\"/><w:right w:w=\"10\" w:type=\"dxa\"/></w:tblCellMar><w:tblLook w:val=\"04A0\" w:firstRow=\"1\" w:lastRow=\"0\" w:firstColumn=\"1\" w:lastColumn=\"0\" w:noHBand=\"0\" w:noVBand=\"1\"/></w:tblPr><w:tblGrid>$grid</w:tblGrid>";
    for my $ri (0 .. $#$rows) {
        my $r = $rows->[$ri];
        my @cells = @$r;
        push @cells, ('') while @cells < $ncol;
        my $trpr = $ri == 0 ? '<w:trPr><w:cantSplit/><w:tblHeader/></w:trPr>' : '<w:trPr><w:cantSplit/></w:trPr>';
        $xml .= "<w:tr>$trpr" . join('', map { cell($w[$_], $cells[$_], ($ri == 0 ? (navy => 1) : (body => 1))) } 0 .. $ncol - 1) . '</w:tr>';
    }
    return $xml . '</w:tbl><w:p><w:pPr><w:spacing w:after="120"/></w:pPr></w:p>';
}

# ---------- cover ----------
sub kv_table {
    my ($title, @pairs) = @_;
    my ($w1, $w2) = (2145, 6840);
    my $xml = "<w:tbl><w:tblPr><w:tblW w:w=\"4994\" w:type=\"pct\"/>$TBL_BORDERS<w:tblCellMar><w:left w:w=\"10\" w:type=\"dxa\"/><w:right w:w=\"10\" w:type=\"dxa\"/></w:tblCellMar><w:tblLook w:val=\"04A0\" w:firstRow=\"1\" w:lastRow=\"0\" w:firstColumn=\"1\" w:lastColumn=\"0\" w:noHBand=\"0\" w:noVBand=\"1\"/></w:tblPr><w:tblGrid><w:gridCol w:w=\"$w1\"/><w:gridCol w:w=\"$w2\"/></w:tblGrid>";
    $xml .= '<w:tr><w:trPr><w:tblHeader/></w:trPr>' . cell($w1 + $w2, $title, navy => 1, span => 2) . '</w:tr>';
    while (@pairs) {
        my ($k, $v) = splice(@pairs, 0, 2);
        $xml .= '<w:tr>' . cell($w1, $k, bold => 1) . cell($w2, $v) . '</w:tr>';
    }
    return $xml . '</w:tbl><w:p/>';
}

sub overview_table {
    my (@rows) = @_;
    my ($w1, $w2) = (2145, 6840);
    my $xml = "<w:tbl><w:tblPr><w:tblW w:w=\"4994\" w:type=\"pct\"/>$TBL_BORDERS<w:tblCellMar><w:left w:w=\"10\" w:type=\"dxa\"/><w:right w:w=\"10\" w:type=\"dxa\"/></w:tblCellMar><w:tblLook w:val=\"04A0\" w:firstRow=\"0\" w:lastRow=\"0\" w:firstColumn=\"1\" w:lastColumn=\"0\" w:noHBand=\"0\" w:noVBand=\"1\"/></w:tblPr><w:tblGrid><w:gridCol w:w=\"$w1\"/><w:gridCol w:w=\"$w2\"/></w:tblGrid>";
    for my $r (@rows) {
        $xml .= '<w:tr>' . cell($w1, $r->[0], navy => 1) . cell($w2, $r->[1]) . '</w:tr>';
    }
    return $xml . '</w:tbl><w:p/>';
}

my $body = '';
my @cover;
if (length($fm{coverrows} // q())) {
    for my $item (split(/\s*;;\s*/, $fm{coverrows})) { my ($k, $v) = split(/\s*\|\s*/, $item, 2); push @cover, $k, ($v // q()); }
} else {
    @cover = (q(Client Name), $fm{client} // q(), q(Project Name), $fm{project} // q(), q(Customization Name), $fm{customization} // q());
}
$body .= kv_table($fm{title} // q(Deployment Package), @cover);
my @ov;
if (length($fm{problem} // '') || length($fm{solution} // '') || length($fm{impact} // '')) {
    my @t;
    push @t, '**Problem:** ' . $fm{problem} if length($fm{problem} // '');
    push @t, '**Solution:** ' . $fm{solution} if length($fm{solution} // '');
    push @t, '**Business Impact:** ' . $fm{impact} if length($fm{impact} // '');
    push @ov, ['Basic Business Overview', join("\n", @t)];
}
if (length($fm{assumptions} // '')) { push @ov, ['Assumptions', join("\n", split(/\s*;;\s*/, $fm{assumptions}))]; }
$body .= overview_table(@ov) if @ov;
my @meta;
push @meta, "Prepared by $fm{author}" if length($fm{author} // '');
push @meta, "Date $fm{date}" if length($fm{date} // '');
push @meta, "Version $fm{version}" if length($fm{version} // '');
$body .= '<w:p><w:r><w:rPr><w:color w:val="666666"/><w:sz w:val="18"/><w:szCs w:val="18"/></w:rPr><w:t xml:space="preserve">' . esc(join('   |   ', @meta)) . '</w:t></w:r></w:p>' if @meta;

# ---------- body blocks ----------
my @blocks;   # { type => h|p|ul|ol|table|break|note, ... }
my $i = 0;
my @para;
my $flush = sub { if (@para) { push @blocks, { type => 'p', text => join(' ', @para) }; @para = (); } };
while ($i < @lines) {
    my $l = $lines[$i];
    if ($l =~ /^\s*$/) { $flush->(); $i++; next; }
    if ($l =~ /^(#{1,3})\s+(.*\S)\s*$/) { $flush->(); push @blocks, { type => 'h', level => length($1), text => $2 }; $i++; next; }
    if ($l =~ /^:::pagebreak\s*$/) { $flush->(); push @blocks, { type => 'break' }; $i++; next; }
    if ($l =~ /^>\s?(.*)$/) { $flush->(); push @blocks, { type => 'note', text => $1 }; $i++; next; }
    if ($l =~ /^\|/) {
        $flush->();
        my @rows;
        while ($i < @lines && $lines[$i] =~ /^\|/) {
            my $row = $lines[$i];
            $i++;
            next if $row =~ /^\|\s*:?-{2,}/;
            $row =~ s/^\|//; $row =~ s/\|\s*$//;
            my @c = map { my $x = $_; $x =~ s/^\s+|\s+$//g; $x } split(/(?<!\\)\|/, $row, -1);
            s/\\\|/|/g for @c;
            push @rows, \@c;
        }
        push @blocks, { type => 'table', rows => \@rows };
        next;
    }
    if ($l =~ /^(\s*)- (.*\S)\s*$/) {
        $flush->();
        my @items;
        while ($i < @lines && $lines[$i] =~ /^(\s*)- (.*\S)\s*$/) { push @items, [int(length($1) / 2), $2]; $i++; }
        push @blocks, { type => 'ul', items => \@items };
        next;
    }
    if ($l =~ /^(\s*)\d+\.\s+(.*\S)\s*$/) {
        $flush->();
        my @items;
        while ($i < @lines && $lines[$i] =~ /^(\s*)\d+\.\s+(.*\S)\s*$/) { push @items, [int(length($1) / 2), $2]; $i++; }
        push @blocks, { type => 'ol', items => \@items };
        next;
    }
    push @para, $l =~ s/^\s+|\s+$//gr;
    $i++;
}
$flush->();

# headings => bookmarks for the table of contents
my $bm = 100;
for my $b (@blocks) { if ($b->{type} eq 'h') { $b->{bm} = '_Toc' . (++$bm) . '00'; } }

# table of contents (static; page numbers appear after right click, Update Field, in Word)
if (lc($fm{toc} // q(yes)) ne q(no)) {
$body .= '<w:p><w:r><w:br w:type="page"/></w:r></w:p>';
$body .= '<w:p><w:pPr><w:pStyle w:val="TOCHeading"/></w:pPr><w:r><w:t>Table of Contents</w:t></w:r></w:p>';
for my $b (grep { $_->{type} eq 'h' && $_->{level} <= 2 } @blocks) {
    my $style = $b->{level} == 1 ? 'TOC1' : 'TOC2';
    $body .= "<w:p><w:pPr><w:pStyle w:val=\"$style\"/></w:pPr><w:hyperlink w:anchor=\"$b->{bm}\" w:history=\"1\"><w:r><w:rPr><w:rStyle w:val=\"Hyperlink\"/></w:rPr><w:t xml:space=\"preserve\">" . esc($b->{text}) . '</w:t></w:r></w:hyperlink></w:p>';
}
$body .= '<w:p><w:r><w:br w:type="page"/></w:r></w:p>';
} else {
    $body .= q(<w:p><w:pPr><w:spacing w:after="120"/></w:pPr></w:p>);   # short documents: no table of contents, no page breaks
}

# numbered lists need their own w:num so each restarts at 1
my @extra_nums;
my $numid = 10;
my $bmid = 0;
for my $b (@blocks) {
    my $t = $b->{type};
    if ($t eq 'h') {
        $body .= "<w:p><w:pPr><w:pStyle w:val=\"Heading$b->{level}\"/></w:pPr><w:bookmarkStart w:id=\"" . (++$bmid) . "\" w:name=\"$b->{bm}\"/><w:r><w:t xml:space=\"preserve\">" . esc($b->{text}) . "</w:t></w:r><w:bookmarkEnd w:id=\"$bmid\"/></w:p>";
    } elsif ($t eq 'p') {
        $body .= '<w:p><w:pPr><w:spacing w:after="120"/></w:pPr>' . runs($b->{text}) . '</w:p>';
    } elsif ($t eq 'note') {
        $body .= '<w:p><w:pPr><w:spacing w:after="120"/></w:pPr>' . runs($b->{text}, '<w:i/><w:iCs/>') . '</w:p>';
    } elsif ($t eq 'break') {
        $body .= '<w:p><w:r><w:br w:type="page"/></w:r></w:p>';
    } elsif ($t eq 'table') {
        $body .= table_xml($b->{rows});
    } elsif ($t eq 'ul') {
        for my $it (@{ $b->{items} }) {
            my $lvl = $it->[0] > 2 ? 2 : $it->[0];
            $body .= "<w:p><w:pPr><w:pStyle w:val=\"ListParagraph\"/><w:numPr><w:ilvl w:val=\"$lvl\"/><w:numId w:val=\"1\"/></w:numPr><w:spacing w:after=\"60\"/></w:pPr>" . runs($it->[1]) . '</w:p>';
        }
        $body .= '<w:p><w:pPr><w:spacing w:after="60"/></w:pPr></w:p>';
    } elsif ($t eq 'ol') {
        # Numbers are written as text with a hanging indent so they render the same in every viewer.
        my @count = (0, 0, 0);
        for my $it (@{ $b->{items} }) {
            my $lvl = $it->[0] > 2 ? 2 : $it->[0];
            $count[$lvl]++;
            $count[$_] = 0 for ($lvl + 1 .. 2);
            my $label = $lvl == 0 ? "$count[0]." : ($lvl == 1 ? chr(96 + ($count[1] > 26 ? 26 : $count[1])) . '.' : "$count[2].");
            my $left = 720 * ($lvl + 1);
            $body .= "<w:p><w:pPr><w:pStyle w:val=\"ListParagraph\"/><w:tabs><w:tab w:val=\"left\" w:pos=\"$left\"/></w:tabs><w:spacing w:after=\"60\"/><w:ind w:left=\"$left\" w:hanging=\"360\"/></w:pPr><w:r><w:t>$label</w:t></w:r><w:r><w:tab/></w:r>" . runs($it->[1]) . '</w:p>';
        }
        $body .= '<w:p><w:pPr><w:spacing w:after="60"/></w:pPr></w:p>';
    }
}

# Word needs a paragraph after a closing table; make that last one tiny so it cannot push a blank page
$body =~ s{<w:p><w:pPr><w:spacing w:after="(?:120|60)"/></w:pPr></w:p>\z}{<w:p><w:pPr><w:spacing w:before="0" w:after="0" w:line="20" w:lineRule="exact"/><w:rPr><w:sz w:val="2"/><w:szCs w:val="2"/></w:rPr></w:pPr></w:p>};

my $sect = '<w:sectPr><w:headerReference w:type="default" r:id="rId9"/><w:footerReference w:type="default" r:id="rId10"/><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" w:header="708" w:footer="708" w:gutter="0"/><w:cols w:space="720"/><w:docGrid w:linePitch="360"/></w:sectPr>';
my $document = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' . "\n"
    . '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><w:body>'
    . $body . $sect . '</w:body></w:document>';

# ---------- numbering: add a decimal list definition and one w:num per numbered list ----------
sub slurp_raw { my ($f) = @_; open(my $fh, '<:raw', $f) or die "cannot read $f: $!"; local $/; my $t = <$fh>; close $fh; return $t; }
my $numbering = slurp_raw("$branding/word/numbering.xml");   # bullets only; numbered lists are written as text

# ---------- package parts ----------
my @t = gmtime();
my $now = sprintf('%04d-%02d-%02dT%02d:%02d:%02dZ', $t[5] + 1900, $t[4] + 1, $t[3], $t[2], $t[1], $t[0]);
my $docname = $fm{customization} // $fm{title} // 'Deployment Package';
my $core = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' . "\n"
    . '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" xmlns:dcmitype="http://purl.org/dc/dcmitype/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
    . '<dc:title>' . esc($docname) . '</dc:title><dc:creator>' . esc($fm{author} // 'Meridian Consulting') . '</dc:creator>'
    . "<dcterms:created xsi:type=\"dcterms:W3CDTF\">$now</dcterms:created><dcterms:modified xsi:type=\"dcterms:W3CDTF\">$now</dcterms:modified></cp:coreProperties>";
my $app = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' . "\n" . '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"><Application>Microsoft Office Word</Application><Company>Meridian Consulting</Company></Properties>';
my $ctypes = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' . "\n"
    . '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="png" ContentType="image/png"/><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'
    . '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
    . '<Override PartName="/word/numbering.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.numbering+xml"/>'
    . '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
    . '<Override PartName="/word/settings.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.settings+xml"/>'
    . '<Override PartName="/word/webSettings.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.webSettings+xml"/>'
    . '<Override PartName="/word/footnotes.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footnotes+xml"/>'
    . '<Override PartName="/word/endnotes.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.endnotes+xml"/>'
    . '<Override PartName="/word/header1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.header+xml"/>'
    . '<Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/>'
    . '<Override PartName="/word/fontTable.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.fontTable+xml"/>'
    . '<Override PartName="/word/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>'
    . '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'
    . '<Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/></Types>';
my $rels = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' . "\n"
    . '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    . '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
    . '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>'
    . '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/></Relationships>';
my $R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships';
my $docrels = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' . "\n"
    . '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    . "<Relationship Id=\"rId1\" Type=\"$R/styles\" Target=\"styles.xml\"/>"
    . "<Relationship Id=\"rId2\" Type=\"$R/numbering\" Target=\"numbering.xml\"/>"
    . "<Relationship Id=\"rId3\" Type=\"$R/settings\" Target=\"settings.xml\"/>"
    . "<Relationship Id=\"rId4\" Type=\"$R/webSettings\" Target=\"webSettings.xml\"/>"
    . "<Relationship Id=\"rId5\" Type=\"$R/fontTable\" Target=\"fontTable.xml\"/>"
    . "<Relationship Id=\"rId6\" Type=\"$R/theme\" Target=\"theme/theme1.xml\"/>"
    . "<Relationship Id=\"rId7\" Type=\"$R/footnotes\" Target=\"footnotes.xml\"/>"
    . "<Relationship Id=\"rId8\" Type=\"$R/endnotes\" Target=\"endnotes.xml\"/>"
    . "<Relationship Id=\"rId9\" Type=\"$R/header\" Target=\"header1.xml\"/>"
    . "<Relationship Id=\"rId10\" Type=\"$R/footer\" Target=\"footer1.xml\"/></Relationships>";

my @parts = (
    ['[Content_Types].xml', encode('UTF-8', $ctypes)],
    ['_rels/.rels', encode('UTF-8', $rels)],
    ['word/document.xml', encode('UTF-8', $document)],
    ['word/_rels/document.xml.rels', encode('UTF-8', $docrels)],
    ['word/numbering.xml', $numbering],
    ['docProps/core.xml', encode('UTF-8', $core)],
    ['docProps/app.xml', encode('UTF-8', $app)],
);
for my $p (qw(word/styles.xml word/settings.xml word/webSettings.xml word/fontTable.xml word/footnotes.xml word/endnotes.xml word/header1.xml word/footer1.xml word/theme/theme1.xml word/_rels/header1.xml.rels word/media/image1.png)) {
    my $raw = slurp_raw("$branding/$p");
    $raw = meridian_type_styles($raw) if $p eq 'word/styles.xml';
    push @parts, [$p, $raw];
}

my $dir = dirname($outfile);
unless (-d $dir) { require File::Path; File::Path::make_path($dir); }
my $tmp = "$outfile.tmp$$";
my $z;
for my $n (0 .. $#parts) {
    my %opt = (Name => $parts[$n][0], Method => ZIP_CM_DEFLATE, Time => time);
    if ($n == 0) { $z = IO::Compress::Zip->new($tmp, %opt) or do { print STDERR "ERROR: zip failed: $ZipError\n"; exit 5; }; }
    else { $z->newStream(%opt) or do { print STDERR "ERROR: zip failed: $ZipError\n"; exit 5; }; }
    $z->print($parts[$n][1]);
}
$z->close;
unlink $outfile if -e $outfile;
rename($tmp, $outfile) or do { print STDERR "ERROR: cannot write $outfile: $!\n"; exit 5; };
printf "OK %s bytes=%d headings=%d tables=%d\n", $outfile, -s $outfile, scalar(grep { $_->{type} eq q(h) } @blocks), 1 + (@ov ? 1 : 0) + scalar(grep { $_->{type} eq 'table' } @blocks);
exit 0;
