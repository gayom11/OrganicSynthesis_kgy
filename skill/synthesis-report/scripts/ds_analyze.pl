#!/usr/bin/perl
#
# Discovery Studio Visualizer 구조 분석 (헤드리스 DiscoveryScript).
#
# 물질에 특화된 내용을 담지 않는다. 분자 파일과 반응 자리 원자 번호를
# 인자로 받아 Discovery Studio 가 실제로 계산한 값만 JSON 으로 내보낸다.
#
# 사용법:
#   perl ds_analyze.pl <작업지시 JSON> <출력 JSON>
#
# 작업지시 JSON:
#   { "molecules": [ { "molecule_id": "...", "file": "...",
#                      "site_atoms": [ {"atom_id": 6, "reaction_id": "X004"} ] } ] }
#
# 주의: SaveImage 는 Discovery Studio 클라이언트 안에서만 동작한다.
#       이 스크립트는 이미지를 만들지 않는다.

use strict;
use warnings;
use JSON::PP;
use MdmDiscoveryScript;

my ($jobFile, $outFile) = @ARGV;
die "사용법: perl ds_analyze.pl <작업지시 JSON> <출력 JSON>\n"
    unless defined $jobFile && defined $outFile;

my $json = JSON::PP->new->pretty->canonical;

# JSON::PP 는 Perl 스칼라의 마지막 사용 문맥에 따라 숫자를 문자열로 내보낸다.
# 수치 항목은 숫자 문맥으로 고정해서 내보낸다.
sub num { my $v = shift; return undef unless defined $v; return $v + 0; }
my $job  = $json->decode(do { local (@ARGV, $/) = ($jobFile); <> });

my %out = (
    tool             => "BIOVIA Discovery Studio Visualizer",
    interface        => "DiscoveryScript (Perl, headless)",
    script           => "ds_analyze.pl",
    image_capability => "SaveImage 는 클라이언트 내부 전용이라 이 스크립트에서 쓰지 않았다",
    molecules        => {},
);

for my $m (@{ $job->{molecules} }) {
    my $id  = $m->{molecule_id};
    my $rec = { molecule_id => $id, file => $m->{file} };

    my $doc = eval { DiscoveryScript::Open($m->{file}) };
    if (!$doc) {
        $rec->{status} = "open_failed";
        $rec->{error}  = "$@";
        $out{molecules}{$id} = $rec;
        next;
    }
    $rec->{status} = "opened";

    # ---- 분자 수준 ----
    my $mols = $doc->Molecules;
    $rec->{molecule_count} = $mols->Count;
    if ($mols->Count) {
        my $mol = $mols->Item(0);
        $rec->{molecule_name} = eval { $mol->Name };
        $rec->{surface_area_a2} = num(eval { $mol->SurfaceArea });
        $rec->{surface_area_source} =
            "Mdm::Molecule->SurfaceArea (Discovery Studio 가 계산한 값)";
        $rec->{formal_charge_sum} = num(eval { $mol->FormalChargeSum });
    }

    # ---- 원자 ----
    my $atoms = $doc->Atoms;
    $rec->{atom_count} = $atoms->Count;
    my (@atomList, %elemCount);
    for my $i (0 .. $atoms->Count - 1) {
        my $a   = $atoms->Item($i);
        my $xyz = eval { $a->XYZ };
        my $e   = eval { $a->ElementSymbol };
        $elemCount{ $e // '?' }++;
        push @atomList, {
            order         => $i + 1,
            id            => num(eval { $a->Id }),
            name          => eval { $a->Name },
            element       => $e,
            x             => $xyz ? num(eval { $xyz->X }) : undef,
            y             => $xyz ? num(eval { $xyz->Y }) : undef,
            z             => $xyz ? num(eval { $xyz->Z }) : undef,
            hybridization => eval { $a->Hybridization },
            bond_count    => num(eval { $a->BondCount }),
            vdw_radius    => num(eval { $a->VdwRadius }),
            atomic_number => num(eval { $a->AtomicNumber }),
            charge        => num(eval { $a->Charge }),
        };
    }
    $rec->{atoms}               = \@atomList;
    $rec->{element_composition} = \%elemCount;

    # ---- 결합 ----
    my $bonds = $doc->Bonds;
    my (@bondList, %bondTypes);
    for my $i (0 .. $bonds->Count - 1) {
        my $b  = $bonds->Item($i);
        my $t  = eval { $b->BondType };
        $bondTypes{ $t // '?' }++;
        push @bondList, {
            atom1_id   => num(eval { $b->Atom1->Id }),
            atom2_id   => num(eval { $b->Atom2->Id }),
            bond_type  => $t,
            bond_order => num(eval { $b->BondOrder }),
            length_a   => num(eval { $b->Length }),
        };
    }
    $rec->{bond_count}      = $bonds->Count;
    $rec->{bonds}           = \@bondList;
    $rec->{bond_type_counts} = \%bondTypes;
    $rec->{aromatic_bond_count} = $bondTypes{aromaticBond} // 0;

    # ---- 분자 표면 ----
    # 표면 종류를 Discovery Studio 가 붙인 이름 그대로 기록한다.
    # 색칠 방식을 임의로 정전기 퍼텐셜이라고 부르지 않는다.
    my $before = $doc->Surfaces->Count;
    my $surf   = eval { $doc->CreateSolidSurface($doc->Atoms) };
    my $after  = $doc->Surfaces->Count;
    if ($surf && $after > $before) {
        my $sf = $doc->Surfaces->Item($after - 1);
        $rec->{surface} = {
            created         => JSON::PP::true,
            name_from_dsv   => eval { $sf->Name },
            volume_a3       => num(eval { $sf->Volume }),
            function_called => 'Mdm::Document->CreateSolidSurface(Atoms)',
            note => "이름은 Discovery Studio 가 붙인 것을 그대로 옮겼다. "
                  . "용매 접근 가능 표면(SAS)과 같다고 단정하지 않는다.",
        };
    }
    else {
        $rec->{surface} = { created => JSON::PP::false, error => "$@" };
    }

    # ---- 반응 자리 거리 (Discovery Studio 거리 모니터) ----
    my @sites;
    for my $site (@{ $m->{site_atoms} || [] }) {
        my $aid = $site->{atom_id};            # 1 부터 센 파일 내 순번
        my $idx = $aid - 1;
        if ($idx < 0 || $idx >= $atoms->Count) {
            push @sites, { atom_id => $aid, status => "out_of_range",
                           reaction_id => $site->{reaction_id} };
            next;
        }
        my $center = $atoms->Item($idx);
        my @dists;
        for my $j (0 .. $atoms->Count - 1) {
            next if $j == $idx;
            my $other = $atoms->Item($j);
            my $mon = eval { $doc->CreateDistanceMonitor($center, $other) };
            next unless $mon;
            my $d = eval { $mon->Distance };
            next unless defined $d;
            push @dists, {
                other_order   => $j + 1,
                other_id      => num(eval { $other->Id }),
                other_element => eval { $other->ElementSymbol },
                distance_a    => num($d),
            };
        }
        push @sites, {
            reaction_id      => $site->{reaction_id},
            atom_id          => $aid,
            atom_order       => $aid,
            element          => eval { $center->ElementSymbol },
            name             => eval { $center->Name },
            hybridization    => eval { $center->Hybridization },
            bond_count       => num(eval { $center->BondCount }),
            vdw_radius       => num(eval { $center->VdwRadius }),
            distances        => \@dists,
            distance_source  => 'Mdm::Document->CreateDistanceMonitor (Discovery Studio 계산)',
            status           => "measured",
        };
    }
    $rec->{site_atoms} = \@sites;

    $out{molecules}{$id} = $rec;
    print STDERR "  $id: 원자 $rec->{atom_count}, 결합 $rec->{bond_count}, "
               . "반응자리 " . scalar(@sites) . "\n";
}

open my $fh, '>', $outFile or die "출력 파일을 열지 못했다: $!";
print $fh $json->encode(\%out);
close $fh;
print STDERR "저장: $outFile\n";
