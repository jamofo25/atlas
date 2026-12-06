#!/usr/bin/env perl
# meridian-preflight.pl - offline checks on a generated SDF project (core Perl only).
#
# Usage: meridian-preflight.pl <sdf-project-dir>   (the folder that contains src/, or the src folder itself)
# Output: FILE <TAB> CODE <TAB> SEVERITY <TAB> MESSAGE per finding, then a PREFLIGHT summary line.
# Exit code: 1 when any E exists. This is NOT SuiteCloud validation (the CLI cannot validate without an
# account); it catches the mistakes that make a deploy fail: bad IDs, wrong lengths, missing files,
# unresolved parameters, malformed XML, leftover template markers, encoding problems.
use strict;
use warnings;
use File::Find;
use File::Basename qw(basename dirname);

my $dir = shift @ARGV;
unless (defined $dir && -d $dir) { print STDERR "usage: meridian-preflight.pl <sdf-project-dir>\n"; exit 2; }
my $src = -d "$dir/src" ? "$dir/src" : $dir;
$src =~ s{/+$}{};
unless (-f "$src/manifest.xml" || -d "$src/Objects") { print STDERR "ERROR: $dir is not an SDF project (no src/manifest.xml)\n"; exit 2; }

my @findings;
my %count = (E => 0, W => 0, I => 0);
sub add { my ($file, $code, $sev, $msg) = @_; $file =~ s{^\Q$src\E/?}{}; push @findings, [$file, $code, $sev, $msg]; $count{$sev}++; }

# root element => [id prefix, max id length]
my %TYPE = (
    usereventscript => ['customscript_', 40], clientscript => ['customscript_', 40], suitelet => ['customscript_', 40],
    mapreducescript => ['customscript_', 40], scheduledscript => ['customscript_', 40], restlet => ['customscript_', 40],
    workflowactionscript => ['customscript_', 40], portlet => ['customscript_', 40], massupdatescript => ['customscript_', 40],
    customrecordtype => ['customrecord_', 40], customlist => ['customlist_', 38],
    entitycustomfield => ['custentity_', 40], transactionbodycustomfield => ['custbody_', 38],
    transactioncolumncustomfield => ['custcol_', 37], itemcustomfield => ['custitem_', 38], crmcustomfield => ['custevent_', 39],
);
my %SCRIPT_TYPE = (usereventscript => 'UserEventScript', clientscript => 'ClientScript', suitelet => 'Suitelet',
    mapreducescript => 'MapReduceScript', scheduledscript => 'ScheduledScript', restlet => 'Restlet',
    workflowactionscript => 'WorkflowActionScript', portlet => 'Portlet', massupdatescript => 'MassUpdateScript');
my %NEEDS_TITLE = map { $_ => 1 } qw(mapreducescript scheduledscript restlet suitelet);
my %STATUS_OK = map { $_ => 1 } qw(RELEASED TESTING NOTSCHEDULED SCHEDULED);
my %LOGLEVEL_OK = map { $_ => 1 } qw(AUDIT DEBUG EMERGENCY ERROR INTERNAL SYSTEM);
my %FIELDTYPE_OK = map { $_ => 1 } qw(CHECKBOX CLOBTEXT CURRENCY DATE DATETIMETZ DOCUMENT EMAIL FLOAT HELP IMAGE INLINEHTML INTEGER MULTISELECT PASSWORD PERCENT PHONE RICHTEXT SELECT TEXT TEXTAREA TIMEOFDAY URL);

sub slurp { my ($f) = @_; open(my $fh, '<:raw', $f) or return undef; local $/; my $t = <$fh>; close $fh; return $t; }

sub xml_wellformed {
    my ($t) = @_;
    $t =~ s/<\?.*?\?>//gs;
    $t =~ s/<!--.*?-->//gs;
    $t =~ s/<!\[CDATA\[.*?\]\]>//gs;
    my @stack;
    pos($t) = 0;
    while ($t =~ /<(\/?)([A-Za-z_][\w:.\-]*)((?:\s+[\w:.\-]+\s*=\s*(?:"[^"]*"|'[^']*'))*)\s*(\/?)>/g) {
        my ($close, $name, $self) = ($1, $2, $4);
        if ($close) {
            return "closing tag </$name> without matching open (open: " . (@stack ? "<$stack[-1]>" : 'none') . ')' unless @stack && $stack[-1] eq $name;
            pop @stack;
        } elsif (!$self) {
            push @stack, $name;
        }
    }
    return "unclosed tag <$stack[-1]>" if @stack;
    my $plain = $t;
    $plain =~ s/<[^>]*>//gs;
    return 'a bare "<" appears in text' if $plain =~ /</;
    return 'an unescaped "&" appears in text (use &amp;)' if $plain =~ /&(?!(?:amp|lt|gt|quot|apos|#\d+|#x[0-9A-Fa-f]+);)/;
    return undef;
}

sub first { my ($x, $n) = @_; return $x =~ /<\Q$n\E>(.*?)<\/\Q$n\E>/s ? $1 : undef; }

# ---------- file inventory ----------
my (@objects, @jsfiles, @allfiles);
find({ no_chdir => 1, wanted => sub {
    return unless -f $_;
    push @allfiles, $_;
    push @objects, $_ if $_ =~ m{/Objects/[^/]+\.xml$};
    push @jsfiles, $_ if $_ =~ m{/FileCabinet/.+\.js$};
} }, $src);
@objects = sort @objects; @jsfiles = sort @jsfiles;

# ---------- project files ----------
for my $f ('manifest.xml', 'deploy.xml') {
    my $p = "$src/$f";
    if (!-f $p) { add($p, 'P01', 'E', "missing $f"); next; }
    my $t = slurp($p);
    if (my $e = xml_wellformed($t)) { add($p, 'P02', 'E', "not well-formed XML: $e"); next; }
    if ($f eq 'manifest.xml') {
        add($p, 'P03', 'E', 'projecttype must be ACCOUNTCUSTOMIZATION') unless $t =~ /projecttype="ACCOUNTCUSTOMIZATION"/;
        add($p, 'P04', 'E', 'manifest must declare feature SERVERSIDESCRIPTING for script objects') if grep({ $_ =~ m{/Objects/customscript_} } @objects) && $t !~ /SERVERSIDESCRIPTING/;
        add($p, 'P05', 'E', 'projectname is empty') if $t =~ /<projectname>\s*<\/projectname>/;
    } else {
        for my $need ('~/FileCabinet/*', '~/Objects/*') {
            add($p, 'P06', 'W', "deploy.xml does not include $need") if index($t, $need) < 0;
        }
    }
}

# ---------- encoding and leftovers on every text file ----------
for my $f (sort @allfiles) {
    next unless $f =~ /\.(?:xml|js|html|css|json|md|txt)$/i;
    my $t = slurp($f);
    next unless defined $t;
    add($f, 'F01', 'E', 'file starts with a byte order mark (use UTF-8 without BOM)') if $t =~ /^\xEF\xBB\xBF/;
    add($f, 'F02', 'W', 'file has CRLF line endings (use LF)') if $t =~ /\r\n/;
    add($f, 'F03', 'E', 'file contains an em dash') if $t =~ /\xE2\x80\x94/;
    add($f, 'F04', 'W', 'file contains non-ASCII characters') if $t =~ /[\x80-\xFF]/ && $t !~ /\xE2\x80\x94/;
    add($f, 'F05', 'E', 'unreplaced template token or DELETE marker left in file') if $t =~ /\{\{[A-Z0-9_]+\}\}|DELETE:/;
    add($f, 'F06', 'E', 'contains [ACCOUNT_SPECIFIC_VALUE], SDF cannot deploy it') if $t =~ /\[ACCOUNT_SPECIFIC_VALUE\]/;
}

# ---------- objects ----------
my (%ids, %deployids, %paramsByJs, %declaredParams, %objectIds);
for my $f (@objects) {
    my $t = slurp($f);
    next unless defined $t;
    (my $clean = $t) =~ s/<!--.*?-->//gs;
    if (my $e = xml_wellformed($t)) { add($f, 'X01', 'E', "not well-formed XML: $e"); next; }
    unless ($clean =~ /<([A-Za-z]+)\s+scriptid="([^"]+)"/) {
        # advanced PDF templates and similar are not generated by this plugin
        add($f, 'X02', 'W', 'no root element with a scriptid attribute');
        next;
    }
    my ($root, $sid) = ($1, $2);
    my $file = basename($f);
    (my $expected = $file) =~ s/\.xml$//;
    $objectIds{$sid} = $root;
    if ($root eq 'savedsearch') { add($f, 'X03', 'E', 'saved search XML must never be generated (Oracle: opaque system-generated definition); put the spec in the deployment package'); next; }
    unless ($TYPE{$root}) { add($f, 'X04', 'W', "object type $root is not generated by the plugin; review by hand"); next; }
    my ($prefix, $max) = @{ $TYPE{$root} };
    add($f, 'X05', 'E', "scriptid $sid must equal the file name ($expected)") if $sid ne $expected;
    add($f, 'X06', 'E', "scriptid $sid must start with $prefix") if index($sid, $prefix) != 0;
    add($f, 'X07', 'E', "scriptid $sid has characters outside a-z, 0-9 and underscore") if $sid !~ /^[a-z0-9_]+$/;
    add($f, 'X08', 'E', sprintf('scriptid %s is %d characters; the limit is %d', $sid, length $sid, $max)) if length($sid) > $max;
    add($f, 'X09', 'W', "scriptid $sid lacks the mrd_ namespace after $prefix") if index($sid, $prefix . 'mrd_') != 0 && index($sid, $prefix) == 0;
    add($f, 'X10', 'E', "duplicate scriptid $sid") if $ids{$sid}++;
    for my $m ($clean =~ m{>\s*(true|false)\s*<}g) { add($f, 'X11', 'E', 'boolean written as true/false (SDF uses T and F)'); last; }

    my $label = first($clean, 'name');
    if ($SCRIPT_TYPE{$root}) {
        add($f, 'S01', 'E', 'script record has no name') unless defined $label && length $label;
        if (defined $label) {
            add($f, 'S02', 'E', sprintf('script name is %d characters; the limit is 40', length $label)) if length($label) > 40;
            add($f, 'S03', 'W', 'script name should look like "MRD | <Readable Name> <TYPE>"') unless $label =~ /^MRD \| \S/;
        }
        my $sf = first($clean, 'scriptfile');
        if (!defined $sf || $sf !~ /^\[(\/SuiteScripts\/[^\]]+\.js)\]$/) {
            add($f, 'S04', 'E', 'scriptfile must look like [/SuiteScripts/Meridian/<Feature Name>/mrd_x.js]');
        } else {
            my $rel = $1;
            my $jsp = "$src/FileCabinet$rel";
            if (!-f $jsp) { add($f, 'S05', 'E', "scriptfile target does not exist in FileCabinet: $rel"); }
            else {
                my $js = slurp($jsp) // '';
                if ($js =~ /\@NScriptType\s+(\w+)/) {
                    add($f, 'S06', 'E', "XML type $root does not match \@NScriptType $1 in $rel") if $1 ne $SCRIPT_TYPE{$root};
                } else { add($f, 'S06', 'W', "no \@NScriptType tag in $rel"); }
                (my $base = basename($rel)) =~ s/\.js$//;
                add($f, 'S07', 'W', "scriptid $sid should equal customscript_$base") if $sid ne "customscript_$base" && $sid !~ /^customscript_\Q$base\E/;
                add($f, 'S08', 'W', 'script file path should be under /SuiteScripts/Meridian/<Feature Name>/') if $rel !~ m{^/SuiteScripts/Meridian/[^/]+/};
                $paramsByJs{$f} = { js => $rel, used => { map { $_ => 1 } $js =~ /\b(custscript_[a-z0-9_]+)\b/g } };
            }
        }
        # parameters
        my %declared;
        while ($clean =~ /<scriptcustomfield\s+scriptid="([^"]+)">(.*?)<\/scriptcustomfield>/gs) {
            my ($pid, $body) = ($1, $2);
            $declared{$pid} = 1;
            $declaredParams{$pid} = $f;
            add($f, 'R01', 'E', "parameter $pid must start with custscript_") if $pid !~ /^custscript_/;
            add($f, 'R02', 'W', "parameter $pid lacks the mrd_ namespace") if $pid !~ /^custscript_mrd_/;
            add($f, 'R03', 'E', sprintf('parameter %s is %d characters; the limit is 40', $pid, length $pid)) if length($pid) > 40;
            add($f, 'R04', 'E', "parameter $pid has characters outside a-z, 0-9 and underscore") if $pid !~ /^[a-z0-9_]+$/;
            my $ft = first($body, 'fieldtype') // '';
            add($f, 'R05', 'E', "parameter $pid has invalid fieldtype '$ft'") unless $FIELDTYPE_OK{$ft};
            my $srt = first($body, 'selectrecordtype') // '';
            add($f, 'R06', 'E', "parameter $pid is $ft but selectrecordtype is empty") if ($ft eq 'SELECT' || $ft eq 'MULTISELECT') && $srt eq '';
            add($f, 'R07', 'E', "parameter $pid has no label") unless length(first($body, 'label') // '');
        }
        # deployments
        my $nd = 0;
        while ($clean =~ /<scriptdeployment\s+scriptid="([^"]+)">(.*?)<\/scriptdeployment>/gs) {
            my ($did, $body) = ($1, $2);
            $nd++;
            add($f, 'D01', 'E', "deployment $did must start with customdeploy_") if $did !~ /^customdeploy_/;
            add($f, 'D02', 'E', sprintf('deployment %s is %d characters; the limit is 40', $did, length $did)) if length($did) > 40;
            add($f, 'D03', 'E', "deployment $did has characters outside a-z, 0-9 and underscore") if $did !~ /^[a-z0-9_]+$/;
            add($f, 'D04', 'E', "duplicate deployment id $did") if $deployids{$did}++;
            add($f, 'D05', 'W', "deployment $did lacks the mrd_ namespace") if $did !~ /^customdeploy_mrd_/;
            my $st = first($body, 'status') // '';
            add($f, 'D06', 'E', "deployment $did has invalid status '$st'") unless $STATUS_OK{$st};
            my $ll = first($body, 'loglevel') // '';
            add($f, 'D07', 'E', "deployment $did has invalid loglevel '$ll'") unless $LOGLEVEL_OK{$ll};
            add($f, 'D08', 'E', "deployment $did ships loglevel $ll; the standard is AUDIT (decision 10)") if $LOGLEVEL_OK{$ll} && $ll ne 'AUDIT';
            add($f, 'D09', 'E', "deployment $did has no title") if $NEEDS_TITLE{$root} && !length(first($body, 'title') // '');
            add($f, 'D10', 'W', "deployment $did is SCHEDULED but has no recurrence block") if $st eq 'SCHEDULED' && $body !~ /<recurrence>/;
            add($f, 'D11', 'E', "deployment $did sets isdeployed to something other than T or F") if (first($body, 'isdeployed') // 'T') !~ /^[TF]$/;
            if ($root =~ /^(?:usereventscript|clientscript|workflowactionscript)$/) {
                my $rt = first($body, 'recordtype') // '';
                add($f, 'D12', 'E', "deployment $did has no recordtype") unless length $rt;
                add($f, 'D13', 'E', "deployment $did recordtype '$rt' must be an upper-case SDF enum without underscores or a [scriptid=...] reference") if length $rt && $rt !~ /^(?:[A-Z0-9]+|\[scriptid=[a-z0-9_]+\])$/;
            }
            while ($body =~ /<(custscript_[a-z0-9_]+)>/g) {
                add($f, 'D14', 'E', "deployment $did sets value for undeclared parameter $1") unless $declared{$1};
            }
        }
        add($f, 'D15', 'W', 'script object has no deployment') unless $nd;
    }
    elsif ($root eq 'customrecordtype') {
        add($f, 'C01', 'E', 'record has no recordname') unless length(first($clean, 'recordname') // '');
        while ($clean =~ /<customrecordcustomfield\s+scriptid="([^"]+)">(.*?)<\/customrecordcustomfield>/gs) {
            my ($fid, $body) = ($1, $2);
            add($f, 'C02', 'E', "field $fid must start with custrecord_") if $fid !~ /^custrecord_/;
            add($f, 'C03', 'W', "field $fid lacks the mrd_ namespace") if $fid !~ /^custrecord_mrd_/;
            add($f, 'C04', 'E', sprintf('field %s is %d characters; the limit is 40', $fid, length $fid)) if length($fid) > 40;
            add($f, 'C05', 'E', "field $fid has characters outside a-z, 0-9 and underscore") if $fid !~ /^[a-z0-9_]+$/;
            add($f, 'C06', 'E', "duplicate field id $fid") if $ids{$fid}++;
            my $ft = first($body, 'fieldtype') // '';
            add($f, 'C07', 'E', "field $fid has invalid fieldtype '$ft'") unless $FIELDTYPE_OK{$ft};
            add($f, 'C08', 'E', "field $fid is $ft but selectrecordtype is empty") if ($ft eq 'SELECT' || $ft eq 'MULTISELECT') && !length(first($body, 'selectrecordtype') // '');
            add($f, 'C09', 'E', "field $fid has no label") unless length(first($body, 'label') // '');
        }
    }
    elsif ($root eq 'customlist') {
        my (%seenAbbrev, %seenId);
        while ($clean =~ /<customvalue\s+scriptid="([^"]*)">(.*?)<\/customvalue>/gs) {
            my ($vid, $body) = ($1, $2);
            add($f, 'L01', 'E', "duplicate list value id '$vid'") if $seenId{$vid}++;
            my $ab = first($body, 'abbreviation') // '';
            add($f, 'L02', 'E', "list abbreviation '$ab' is used more than once") if length $ab && $seenAbbrev{$ab}++;
            add($f, 'L03', 'E', 'a list value has no value text') unless length(first($body, 'value') // '');
        }
        add($f, 'L04', 'E', 'list has no values') unless %seenId;
    }
    else {
        # custom field objects on standard records
        my $ft = first($clean, 'fieldtype') // '';
        add($f, 'C07', 'E', "field $sid has invalid fieldtype '$ft'") unless $FIELDTYPE_OK{$ft};
        add($f, 'C08', 'E', "field $sid is $ft but selectrecordtype is empty") if ($ft eq 'SELECT' || $ft eq 'MULTISELECT') && !length(first($clean, 'selectrecordtype') // '');
        add($f, 'C09', 'E', "field $sid has no label") unless length(first($clean, 'label') // '');
        add($f, 'C10', 'W', "field $sid sets no applies-to flag") unless $clean =~ /<(?:applies?to|body|col)[a-z]+>T</;
        add($f, 'C11', 'W', 'documentation-derived shape; no real export exists, flag as unvalidated in the handoff');
    }
}

# ---------- cross-references ----------
for my $f (@objects) {
    my $t = slurp($f) // next;
    (my $clean = $t) =~ s/<!--.*?-->//gs;
    while ($clean =~ /\[scriptid=([a-z0-9_]+)(?:\.[A-Za-z0-9_]+)?\]/g) {
        my $target = $1;
        next if exists $objectIds{$target} || $ids{$target};
        if ($target =~ /^customsearch_/) { add($f, 'Z01', 'I', "$target is a saved search; it must exist in the account before the parameter value deploys"); }
        else { add($f, 'Z02', 'W', "reference [scriptid=$target] is not defined in this project; fine only if it already exists in the account"); }
    }
}
for my $obj (sort keys %paramsByJs) {
    my $info = $paramsByJs{$obj};
    my $t = slurp($obj) // '';
    my %decl = map { $_ => 1 } $t =~ /<scriptcustomfield\s+scriptid="([^"]+)"/g;
    for my $p (sort keys %{ $info->{used} }) {
        add($obj, 'Z03', 'E', "$info->{js} reads parameter $p but the script XML does not declare it") unless $decl{$p};
    }
    for my $p (sort keys %decl) {
        add($obj, 'Z04', 'W', "parameter $p is declared in the XML but never referenced in $info->{js}") unless $info->{used}{$p};
    }
}

# ---------- FileCabinet scripts ----------
my %referenced;
for my $f (@objects) {
    my $t = slurp($f) // next;
    $referenced{$1} = 1 if $t =~ /<scriptfile>\[([^\]]+)\]<\/scriptfile>/;
}
for my $f (@jsfiles) {
    (my $rel = $f) =~ s{^\Q$src\E/FileCabinet}{};
    my $b = basename($f);
    if ($rel =~ m{^/SuiteScripts/Meridian/}) {
        add($f, 'J01', 'W', 'Meridian script files should be named mrd_<type>_<name>.js') unless $b =~ /^mrd_[a-z0-9_.]+\.js$/;
        add($f, 'J02', 'W', 'client context belongs in the repo, not the file name; use lowercase snake case') if $b =~ /[A-Z\s-]/;
    }
    add($f, 'J03', 'W', 'script file is not referenced by any script object and is not an mrd_utility library') if !$referenced{$rel} && $b !~ /^(?:mrd_utility_|mrd_common_functions|.*\.browser\.js$)/ && $rel =~ m{^/SuiteScripts/Meridian/} && ($b =~ /^mrd_(?:ue|cs|mr|sl|rl|ss|wfa|pl|mu)_/) && !_attached_by_ue($f);
}
sub _attached_by_ue {
    my ($f) = @_;
    my $b = basename($f);
    for my $o (@jsfiles) { my $t = slurp($o) // next; return 1 if $t =~ /clientScriptModulePath\s*=\s*['"][^'"]*\Q$b\E/ || $t =~ /clientScriptModulePath\s*=\s*['"]\.\/\Q$b\E/ || $t =~ /clientScriptModulePath[^\n]*\Q$b\E/; }
    return 0;
}

for my $x (sort { $a->[0] cmp $b->[0] || $a->[1] cmp $b->[1] } @findings) { print join("\t", @$x), "\n"; }
printf "PREFLIGHT objects=%d scripts=%d E=%d W=%d I=%d (not SuiteCloud validation)\n", scalar(@objects), scalar(@jsfiles), $count{E}, $count{W}, $count{I};
exit($count{E} ? 1 : 0);
