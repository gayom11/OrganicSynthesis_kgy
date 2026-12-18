#!/usr/bin/perl
#
# Discovery Studio Visualizer 보고서용 3D 이미지 저장.
#
# 이 스크립트는 Discovery Studio 클라이언트 안에서 실행해야 한다.
# SaveImage 는 클라이언트 밖(헤드리스 perl)에서는 동작하지 않는다.
#
# 확인한 사실: SaveImage 는 이 스크립트가 DiscoveryScript::Open 으로 직접 연
# 문서에서만 파일을 만든다. Documents() 로 가져온 문서(사용자가 File > Open
# 으로 연 것)에서는 오류 없이 빈 결과만 남는다. 그래서 아래 반복문은 분자마다
# 스스로 문서를 연다.
#
# 사용 순서:
#   1. Discovery Studio Visualizer 창을 앞으로 가져온다.
#   2. File > Open 으로 이 스크립트를 연다. (.pl 을 열면 그 자리에서 실행된다.)
#   이미지는 작업 지시(ds_render_job.json)의 output_dir 에 저장된다.
#
# 작업 지시에 only_molecule 이 있으면 그 분자 하나만, 없으면 전부 처리한다.
#
# 물질에 특화된 값을 이 코드에 직접 쓰지 않는다.
# 반응 자리 원자 번호와 대상 분자는 작업 지시 파일에서 읽는다.

use strict;
use warnings;
use MdmDiscoveryScript;

# ---------------------------------------------------------------
# 작업 지시 파일
# ---------------------------------------------------------------
my $JOB;
{
    my @cands;
    push @cands, $ENV{DS_RENDER_JOB} if $ENV{DS_RENDER_JOB};
    my $dir = $0; $dir =~ s{[\\/][^\\/]+$}{};
    push @cands, "$dir/ds_render_job.json" if length $dir;
    push @cands, 'ds_render_job.json';
    for my $c (@cands) { if (-f $c) { $JOB = $c; last } }
    die "작업 지시 파일(ds_render_job.json)을 찾지 못했다:\n  "
        . join("\n  ", @cands) . "\n" unless $JOB;
}

open my $jf, '<', $JOB or die "작업 지시 파일을 열지 못했다: $!\n";
my $text = do { local $/; <$jf> };
close $jf;

my @molecules;
while ($text =~ /\{\s*"molecule_id"\s*:\s*"([^"]+)"\s*,\s*"file"\s*:\s*"([^"]+)"\s*,\s*"sites"\s*:\s*\[([^\]]*)\]\s*\}/g) {
    # 먼저 지역 변수로 받는다. 안쪽에서 다시 정규식을 쓰면 $1~$3 이 덮어써진다.
    my ($mid, $mfile, $msites) = ($1, $2, $3);
    my @s = ($msites =~ /(\d+)/g);
    push @molecules, { id => $mid, file => $mfile, sites => \@s };
}
die "작업 지시에 분자가 없다.\n" unless @molecules;

my ($outDir) = $text =~ /"output_dir"\s*:\s*"([^"]+)"/;
$outDir ||= 'C:/ds_render_out';

# 표시 양식 목록. kinds 가 없으면 only_kind, 그것도 없으면 ball_and_stick.
my @KINDS;
if ($text =~ /"kinds"\s*:\s*\[([^\]]*)\]/) {
    my $k = $1;
    @KINDS = ($k =~ /"([^"]+)"/g);
}
unless (@KINDS) {
    my ($only) = $text =~ /"only_kind"\s*:\s*"([^"]+)"/;
    @KINDS = ($only || 'ball_and_stick');
}

# 표면을 만들 분자를 따로 정할 수 있다. 목록이 없으면 모든 분자에 적용한다.
my %SURFACE_ONLY;
my $surfaceLimited = 0;
if ($text =~ /"surface_molecules"\s*:\s*\[([^\]]*)\]/) {
    my $s = $1;
    my @ids = ($s =~ /"([^"]+)"/g);
    if (@ids) { $surfaceLimited = 1; $SURFACE_ONLY{$_} = 1 for @ids }
}

# only_molecule 이 있으면 그 분자만 남긴다.
my ($onlyMol) = $text =~ /"only_molecule"\s*:\s*"([^"]+)"/;
if (defined $onlyMol && length $onlyMol) {
    @molecules = grep { $_->{id} eq $onlyMol } @molecules;
    die "작업 지시에서 $onlyMol 을 찾지 못했다.\n" unless @molecules;
}

printf("대상 분자 %d개, 표시 양식 %s\n", scalar @molecules, join(', ', @KINDS));

sub esc { my $s = shift // ''; $s =~ s/\\/\\\\/g; $s =~ s/"/\\"/g; return $s }

# ---------------------------------------------------------------
# 분자 하나를 한 가지 양식으로 저장한다.
# ---------------------------------------------------------------
sub render_one {
    my ($target, $kind) = @_;
    my $name = $target->{id};
    my $sites = $target->{sites} || [];

    my $doc = eval { DiscoveryScript::Open($target->{file}) };
    unless ($doc) {
        print "열지 못했다: $target->{file}\n";
        return 0;
    }
    my $atomCount = eval { $doc->Atoms->Count } || 0;
    printf("  %s (%s): 원자 %d개, 반응 자리 %s\n", $name, $kind, $atomCount,
           (@$sites ? join(', ', @$sites) : '없음'));

    # 표시 양식
    eval { $doc->SelectAll(); };
    eval { $doc->SetAtomDisplayStyle(Mdm::styleAtomBallAndStick) };
    eval { $doc->DeselectAll(); };

    # 반응 자리에 이름표
    my $atoms = $doc->Atoms;
    for my $sid (@$sites) {
        my $i = $sid - 1;
        next if $i < 0 || $i >= $atomCount;
        my $a = eval { $atoms->Item($i) } or next;
        eval { $a->Select(); $doc->SetLabelText($a->Name); $doc->DeselectAll(); };
    }

    # 표면
    my $surfaceName = '';
    if ($kind eq 'surface') {
        my $before = eval { $doc->Surfaces->Count } || 0;
        my $surf = eval { $doc->CreateSolidSurface($doc->Atoms) };
        my $after = eval { $doc->Surfaces->Count } || 0;
        if ($surf && $after > $before) {
            $surfaceName = eval { $doc->Surfaces->Item($after - 1)->Name } || '';
            print "    표면 생성: $surfaceName\n";
        } else {
            print "    표면 생성 실패\n";
        }
    }

    eval { $doc->Center() };
    eval { $doc->UpdateViews() };

    # 이미지 저장. 파일이 실제로 만들어진 경우만 성공으로 본다.
    my @FORMATS = qw(png PNG bmp BMP jpg tif gif);
    my $path = "$outDir/${name}_$kind.png";
    unlink $path if -f $path;

    my ($usedFmt, $bytes) = (undef, 0);
    for my $fmt (@FORMATS) {
        my $ok = eval { $doc->SaveImage($path, $fmt); 1 };
        if ($ok && -f $path && -s $path) { ($usedFmt, $bytes) = ($fmt, -s $path); last }
    }
    unless ($usedFmt) {
        my $ok = eval { $doc->SaveImage($path); 1 };
        ($usedFmt, $bytes) = ('(no format arg)', -s $path)
            if $ok && -f $path && -s $path;
    }
    print($usedFmt ? "    저장: $path ($usedFmt, $bytes bytes)\n"
                   : "    저장 실패: $path\n");

    # 기록
    my $logPath = "$outDir/ds_render_log_${name}_$kind.json";
    if (open my $lf, '>', $logPath) {
        printf $lf "{\n \"tool\": \"BIOVIA Discovery Studio Visualizer\",\n"
                 . " \"interface\": \"DiscoveryScript (Perl, Discovery Studio 클라이언트 안에서 실행)\",\n"
                 . " \"script\": \"ds_render.pl\",\n"
                 . " \"molecule_id\": \"%s\",\n \"kind\": \"%s\",\n"
                 . " \"atom_count\": %d,\n"
                 . " \"site_atoms\": [%s],\n"
                 . " \"file\": \"%s\",\n \"format_arg\": %s,\n \"bytes\": %d,\n"
                 . " \"surface_name_from_dsv\": %s,\n"
                 . " \"save_image_note\": \"파일이 실제로 만들어진 경우만 성공으로 기록했다.\"\n}\n",
            esc($name), esc($kind), $atomCount, join(',', @$sites),
            esc($path), ($usedFmt ? '"' . esc($usedFmt) . '"' : 'null'),
            ($bytes || 0),
            (length $surfaceName ? '"' . esc($surfaceName) . '"' : 'null');
        close $lf;
    }

    # 저장을 마친 뒤에만 닫는다. 저장 전에 문서를 닫거나 다른 문서를 모두
    # 닫으면 SaveImage 가 빈 파일을 남긴다.
    eval { $doc->Close() };
    return $usedFmt ? 1 : 0;
}

# ---------------------------------------------------------------
my ($done, $failed) = (0, 0);
for my $m (@molecules) {
    for my $kind (@KINDS) {
        next if $kind eq 'surface' && $surfaceLimited && !$SURFACE_ONLY{$m->{id}};
        if (render_one($m, $kind)) { $done++ } else { $failed++ }
    }
}
printf("끝. 저장 %d개, 실패 %d개. 저장 위치: %s\n", $done, $failed, $outDir);
