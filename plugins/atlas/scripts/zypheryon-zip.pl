#!/usr/bin/env perl
# zypheryon-zip.pl - create, verify and list .zip files using core Perl only (no zip/unzip binaries needed).
#
# Usage:
#   zypheryon-zip.pl create <source_dir> <dest_zip> [--require <entry> ...]
#   zypheryon-zip.pl verify <zip> [--require <entry> ...]
#   zypheryon-zip.pl list   <zip>
#
# The archive root is the CONTENTS of <source_dir> (no wrapping folder). Entry names use '/' and must be
# printable ASCII. Finder and Explorer metadata files are skipped. Exit codes:
#   0 ok, 2 usage/missing input, 4 non-ASCII names, 5 archive failed verification
use strict;
use warnings;
use File::Find;
use File::Basename qw(basename dirname);
use File::Path qw(make_path);
use Cwd qw(abs_path);
use IO::Compress::Zip qw($ZipError :zip_method);
use IO::Uncompress::Unzip qw($UnzipError);

sub fail { my ($code, $msg) = @_; print STDERR "ERROR: $msg\n"; exit $code; }

sub parse_required {
    my @a = @_;
    my @req;
    while (@a) {
        my $x = shift @a;
        if ($x eq '--require') { push @req, shift @a if @a; }
    }
    return @req;
}

sub skip_name {
    my ($base) = @_;
    return 1 if $base =~ /^(?:\.DS_Store|Thumbs\.db|desktop\.ini|__MACOSX|\.git)$/;
    return 1 if $base =~ /^\._/;
    return 1 if $base =~ /^~\$/;
    return 0;
}

sub verify_zip {
    my ($zip, @req) = @_;
    my $u = IO::Uncompress::Unzip->new($zip) or fail(5, "cannot open archive: $UnzipError");
    my @names;
    my $status;
    for ($status = 1; $status > 0; $status = $u->nextStream()) {
        my $name = $u->getHeaderInfo()->{Name};
        push @names, $name;
        my ($buf, $rc);
        while (($rc = $u->read($buf)) > 0) { }
        fail(5, "integrity failure reading $name: $UnzipError") if $rc < 0;
    }
    fail(5, "archive read error: $UnzipError") if $status < 0;
    fail(5, 'archive is empty') unless @names;
    for my $n (@names) {
        fail(5, "backslash in entry name: $n") if $n =~ /\\/;
        fail(5, "entry name starts with ./ or /: $n") if $n =~ m{^(?:\./|/)};
        fail(5, "metadata entry present: $n") if $n =~ m{(?:^|/)(?:\.DS_Store|__MACOSX|\._[^/]*)(?:/|$)};
        fail(5, "non-ASCII entry name: $n") if $n =~ /[^\x20-\x7E]/;
    }
    my %have = map { $_ => 1 } @names;
    for my $r (@req) {
        my $ok = $have{$r};
        if (!$ok && $r =~ m{/$}) { $ok = grep { index($_, $r) == 0 } @names; }
        fail(5, "required entry missing: $r") unless $ok;
    }
    return @names;
}

my $cmd = shift @ARGV // '';

if ($cmd eq 'create') {
    my ($src, $dest) = splice(@ARGV, 0, 2);
    my @req = parse_required(@ARGV);
    fail(2, 'usage: zypheryon-zip.pl create <source_dir> <dest_zip> [--require entry ...]') unless defined $src && defined $dest;
    fail(2, "source folder not found: $src") unless -d $src;
    $src = abs_path($src);
    my $destdir = dirname($dest);
    make_path($destdir) unless -d $destdir;
    $destdir = abs_path($destdir);
    my $destabs = "$destdir/" . basename($dest);
    fail(2, 'destination must not be inside the source folder') if index($destabs, "$src/") == 0;

    my @files;
    find({
        no_chdir => 1,
        preprocess => sub { return grep { $_ ne '.' && $_ ne '..' && !skip_name($_) } @_; },
        wanted => sub {
            return if -d $File::Find::name;
            my $rel = substr($File::Find::name, length($src) + 1);
            $rel =~ s{\\}{/}g;
            push @files, $rel;
        },
    }, $src);
    fail(5, 'nothing to archive (folder is empty)') unless @files;
    @files = sort @files;
    for my $f (@files) {
        fail(4, "non-ASCII characters in file name: $f (rename it first)") if $f =~ /[^\x20-\x7E]/;
    }

    my $tmp = "$destabs.tmp$$";
    my $z;
    for my $i (0 .. $#files) {
        my $rel = $files[$i];
        my $mtime = (stat("$src/$rel"))[9] // time;
        $mtime = 315532800 if $mtime < 315532800;
        my %opt = (Name => $rel, Time => $mtime, Method => ZIP_CM_DEFLATE, CanonicalName => 1);
        if ($i == 0) {
            $z = IO::Compress::Zip->new($tmp, %opt) or fail(5, "zip failed: $ZipError");
        } else {
            $z->newStream(%opt) or fail(5, "zip failed: $ZipError");
        }
        open(my $fh, '<:raw', "$src/$rel") or fail(2, "cannot read $rel: $!");
        my $buf;
        while (read($fh, $buf, 65536)) { $z->print($buf) or fail(5, "zip write failed: $ZipError"); }
        close $fh;
    }
    $z->close or fail(5, "zip close failed: $ZipError");

    my @names = verify_zip($tmp, @req);
    unlink $destabs if -e $destabs;
    rename($tmp, $destabs) or fail(5, "cannot move archive into place: $!");
    printf "OK %s entries=%d bytes=%d\n", $destabs, scalar(@names), -s $destabs;
    exit 0;
}
elsif ($cmd eq 'verify') {
    my $zip = shift @ARGV;
    fail(2, 'usage: zypheryon-zip.pl verify <zip> [--require entry ...]') unless defined $zip;
    fail(2, "archive not found: $zip") unless -f $zip;
    my @names = verify_zip($zip, parse_required(@ARGV));
    printf "OK %s entries=%d\n", $zip, scalar(@names);
    exit 0;
}
elsif ($cmd eq 'list') {
    my $zip = shift @ARGV;
    fail(2, 'usage: zypheryon-zip.pl list <zip>') unless defined $zip;
    fail(2, "archive not found: $zip") unless -f $zip;
    my $u = IO::Uncompress::Unzip->new($zip) or fail(5, "cannot open archive: $UnzipError");
    my $status;
    for ($status = 1; $status > 0; $status = $u->nextStream()) {
        print $u->getHeaderInfo()->{Name}, "\n";
    }
    exit 0;
}
else {
    fail(2, 'usage: zypheryon-zip.pl create|verify|list ...');
}
