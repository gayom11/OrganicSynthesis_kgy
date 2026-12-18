## 10. Discovery Studio 구조 및 접근성 분석

### 10.1 구조 검증

Discovery Studio Visualizer는 Phase 7 MOPAC PM7 최적화 좌표에서 분자 7종(M01~M07)의 구조를 읽어 MOPAC 원본과 대조했다. 검증한 여덟 가지 항목은 원자 수, 원소 조성, 원자 순서, 원소 순서, 좌표, 결합 수, 결합 연결성, 비방향족 결합 차수였다. 7/7 통과했고, 좌표·원자 수·결합을 MOPAC 원본과 대조한 결과 최대 차이는 0.00 Å이었다. 구조를 새로 최적화하지 않았고, MOPAC 좌표를 그대로 사용했다. Discovery Studio가 생성한 표면의 이름은 프로그램이 붙인 것을 그대로 사용했으며, 이를 용매 접근 가능 표면(SAS)과 같다고 단정하지 않는다.

### 10.2 반응 부위 입체 접근성

반응 부위 12곳에 대해, Discovery Studio가 MOPAC 좌표에서 직접 읽은 원자 사이 거리와 분자 표면적을 구하고, 그 거리에서 산술로 이웃 원자 수를 세었다. Discovery Studio가 직접 계산한 값과 거기서 산술로 센 값은 구분했다.

주요 수치는 다음과 같다(반응 부위 접근성 분석, T5 참조).

- X004 반응물 M01 C2: nearest nonbonded heavy atom 2.407 Å, 4 Å 내 heavy atom 9개 중 nonbonded 6개
- X004 반응물 M02 S6: nearest 2.732 Å, 4 Å 내 heavy 4개 중 nonbonded 3개
- X019 반응물 M06 N13: nearest 2.417 Å, 4 Å 내 heavy 6개 중 nonbonded 5개
- X019 반응물 M07 C2: nearest 2.488 Å, 4 Å 내 heavy 4개 중 nonbonded 2개

### 10.3 3D 구조 이미지

보고서용 3D 화면 이미지는 Discovery Studio Visualizer 2025 Client v25.1.0으로 MOPAC PM7 최적화 좌표를 읽어 공-막대 모형으로 표시한 것이다. 구조를 다시 최적화하지 않았다. 이미지는 사용자가 클라이언트 화면을 직접 캡처한 것이며, DiscoveryScript의 SaveImage 자동 저장 출력이 아니다. SaveImage는 여러 형식 인자에서 0바이트로 실패했고, 원인은 끝내 밝히지 못했다.

![그림 7. 반응 부위의 3D 입체 환경. Discovery Studio가 MOPAC 최적화 좌표에서 직접 읽은 원자 사이 거리와 분자 표면적. 정성적 비교이며 반응성 예측이 아니다.](../results/vortioxetine_full/structure_visualization/figures/fig1_reaction_site_accessibility.png){width=11}

![그림 8. Discovery Studio Visualizer로 본 3D 구조. MOPAC PM7 최적화 좌표를 읽은 공-막대 모형. 사용자가 클라이언트 화면을 직접 캡처했고 SaveImage 출력이 아니다.](../results/vortioxetine_full/structure_visualization/figures/fig3_dsv_3d_structures.png){width=11}

### 10.4 해석의 한계

표면적과 거리는 대표 입체구조 하나에서 계산한 값이라 분자가 실제로 가질 수 있는 모든 구조를 대표하지 않으며, 촉매가 실제로 어느 방향에서 접근하는지도 확인하지 않았다. 접근성은 정성적 비교이므로 수율이나 활성화 에너지의 근거가 되지 않으며, 전자적 성질(전하, HOMO/LUMO)과 입체적 성질(거리, 표면적)은 서로 다른 종류의 값이다.
