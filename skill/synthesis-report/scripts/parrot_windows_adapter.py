#!/usr/bin/env python
"""Windows에서 Parrot inference.py 를 그대로 실행하기 위한 얇은 어댑터.

Parrot 저장소는 Linux에서만 시험되었다. Windows에서 두 가지가 걸린다.

1. pandarallel 이 spawn 방식으로 작업자를 만들면 작업자 프로세스가 저장소의
   `caonicalize_rxn_smiles` 전역 이름을 찾지 못해 NameError 로 끝난다.
2. sentencepiece 를 import 하면 접근 위반으로 프로세스가 죽는다. Parrot 은 BERT 토크나이저만
   쓰므로 그 환경에서는 sentencepiece 를 설치하지 않는다(이 어댑터가 확인만 한다).

이 어댑터는 모델, 체크포인트, 설정, 빔 설정, 입력, 출력 형식을 하나도 바꾸지 않는다.
`parallel_apply` 를 같은 함수의 직렬 `apply` 로 바꿀 뿐이라 계산 결과는 동일하다.
그 뒤 저장소의 `inference.main` 을 그대로 호출한다.

저장소 폴더에서 실행한다. 인자는 inference.py 와 같다.
"""
import argparse
import sys
from pathlib import Path


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config_path", required=True)
    ap.add_argument("--input_path", required=True)
    ap.add_argument("--output_path", required=True)
    ap.add_argument("--num_workers", type=int, default=1)
    ap.add_argument("--inference_batch_size", type=int, default=1)
    ap.add_argument("--gpu", type=int, default=-1)
    ap.add_argument("--repo", default=".", help="Parrot 저장소 경로(기본값은 현재 폴더)")
    args = ap.parse_args()

    repo = Path(args.repo).resolve()
    sys.path.insert(0, str(repo))

    try:
        import sentencepiece  # noqa: F401
        print("경고: 이 환경에 sentencepiece 가 있다. Windows에서 import 중 죽을 수 있다.",
              file=sys.stderr)
    except ImportError:
        pass

    import pandas as pd

    def serial_apply(self, func, *a, **k):
        """pandarallel 의 parallel_apply 를 같은 함수의 직렬 apply 로 대체한다."""
        return self.apply(func)

    pd.Series.parallel_apply = serial_apply
    pd.DataFrame.parallel_apply = serial_apply

    import pandarallel.core as pandarallel_core
    from pandarallel import pandarallel as pandarallel_mod

    def no_init(*a, **k):
        print("pandarallel 초기화를 건너뛰고 직렬 apply 를 쓴다(Windows 대응).", flush=True)

    pandarallel_mod.initialize = no_init
    pandarallel_core.pandarallel = pandarallel_mod

    import inference

    ns = argparse.Namespace(config_path=args.config_path,
                            input_path=args.input_path,
                            output_path=args.output_path,
                            num_workers=args.num_workers,
                            inference_batch_size=args.inference_batch_size,
                            gpu=args.gpu)
    inference.main(ns, debug=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
