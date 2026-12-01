// Hand-traced cutouts of the four approved concept renders. The PNGs are
// never edited: paths crop the photographic pixels at runtime in source space.
// A single view is projected as a restrained 2.5D rig, not a reconstructed 3D mesh.
const registration = {
  bolt:{
    bulk:.097, limb:.091, head:[550,314,.080,.091],
    neck:[[545,442],[544,482],446,470,'M476 435 L615 439 L608 462 L592 471 L586 489 L552 494 L522 483 L503 474 L492 464 L479 459Z'],
    shell:[[552,835], 'M348 566 Q346 526 375 493 L400 470 L446 476 L471 460 H594 L623 470 Q703 453 737 492 L764 524 L779 591 L763 708 L744 763 L727 797 L676 810 L664 829 L641 862 L602 872 L529 873 L505 852 L465 817 L431 798 L367 782 L349 716Z'],
    maskHead:'M298 246 L314 212 L403 138 Q415 133 450 137 L514 145 L528 133 L589 133 L626 151 L705 159 L733 170 L739 129 L705 108 L550 88 Q533 79 533 58 Q532 33 552 35 L712 68 L748 84 L779 124 L789 144 L780 195 L777 226 L798 248 L814 268 L808 332 L792 386 L774 416 L674 442 L639 451 L544 455 L474 449 L442 439 L383 431 L344 421 L328 401 L302 358Z',
    arms:[
      [[[768,550],[789,669],'M735 489 Q774 484 799 512 L810 558 Q814 587 802 605 L801 634 L816 656 L804 678 L775 688 L759 657 L765 616 L748 592Z'],[[789,669],[838,813],'M775 648 L807 646 L821 668 L853 709 L875 786 L867 801 L847 823 L817 822 L802 794 L796 763 L774 720 L763 694Z'],[[838,813],[827,901],'M814 804 L846 799 L865 819 L873 846 L877 886 L857 926 L832 950 L797 963 L780 950 L784 938 L814 916 L827 895 L803 905 L787 893 L796 868 L807 839Z','M810 918 L832 888 L844 883 L866 892 L858 915 L832 950 L797 963 L780 950 L784 938Z']],
      [[[347,550],[268,665],'M262 581 L267 553 L288 506 L307 483 L336 475 L359 478 L383 499 L385 548 L367 582 L350 598 L322 616 L301 645 L304 666 L285 687 L256 684 L232 667 L231 651 L246 632 L271 611 L284 590Z'],[[268,665],[248,817],'M243 633 L267 632 L292 646 L308 669 L291 698 L296 718 L290 782 L282 810 L260 827 L230 832 L207 815 L207 777 L203 748 L213 686 L236 666Z'],[[248,817],[270,920],'M241 798 Q266 794 280 814 L285 827 L307 828 L332 851 L348 884 L350 908 L336 914 L325 906 L319 879 L302 871 L297 891 L302 914 L325 937 L345 946 L344 966 L330 974 L306 968 L285 975 L261 964 L238 950 L225 921 L221 887 L219 850 L229 828Z','M245 916 L266 901 L287 906 L304 925 L325 937 L345 946 L344 966 L329 974 L306 968 L284 973 L259 962 L242 948Z']]
    ],
    legs:[
      [[[643,842],[652,988],'M604 808 L653 797 L674 815 L689 874 L692 945 L713 965 L717 991 L697 1012 L650 1023 L616 1011 L602 985 L606 968 L628 946 L620 931 L608 895Z'],[[652,988],[643,1139],'M604 971 L621 955 L666 946 L696 954 L714 965 L714 994 L699 1020 L697 1088 L688 1137 L664 1153 L626 1164 L594 1147 L591 1120 L605 1085 L625 1040 L625 1016 L605 1007Z'],[[670,1251],'M592 1131 L612 1123 L639 1138 L670 1135 L686 1129 L715 1146 L762 1176 L784 1196 L794 1234 L788 1246 L745 1259 L681 1260 L623 1248 L576 1236 L557 1228 L554 1213 L560 1188Z']],
      [[[453,829],[426,981],'M420 807 Q436 793 462 798 L492 828 L490 871 L479 918 L465 950 L477 965 L484 995 L475 1015 L446 1030 L397 1032 L376 1019 L373 996 L377 974 L393 954 L402 922 L410 873Z'],[[426,981],[393,1141],'M381 965 L399 951 L431 950 L469 960 L484 980 L480 1005 L466 1025 L460 1067 L441 1125 L432 1157 L411 1173 L372 1167 L350 1140 L346 1115 L358 1095 L378 1083 L390 1041 L390 1024 L372 1006 L373 984Z'],[[401,1287],'M335 1149 L352 1136 L374 1153 L402 1151 L432 1151 L452 1169 L475 1205 L491 1246 L493 1276 L481 1287 L369 1291 L326 1277 L306 1267 L306 1244 L318 1201Z']]
    ]
  },
  reginald:{
    bulk:.104,limb:.112,head:[566,141,.095,.1],
    neck:[[555,177],[572,233],204,219,'M538 171 L559 174 L570 195 L575 211 L590 226 L586 243 L567 245 L550 239 L537 225 L535 205 L542 195Z'],
    shell:[[580,594],'M478 264 L498 247 L513 221 L518 213 L548 221 L565 219 L591 241 L617 246 L632 272 L657 282 L664 306 L658 345 L643 390 L647 450 L646 495 L640 528 L647 569 L646 635 L638 675 L622 716 L613 731 L603 658 L582 642 L564 678 L532 746 L503 820 L477 907 L450 1035 L431 997 L432 911 L438 835 L452 751 L465 675 L480 598 L499 552 L520 503 L542 482 L537 440 L511 417 L500 389 L482 357 L464 324 L467 292Z'],
    maskHead:'M494 31 Q539 4 604 10 Q617 12 614 34 L612 75 L611 82 Q645 80 650 91 Q653 98 620 111 L620 119 L631 125 L638 129 L635 144 L632 145 L633 209 L628 231 L622 235 L614 231 L606 214 L597 210 L580 209 L572 226 L554 227 L550 199 L538 181 L531 176 L529 164 L520 159 L515 149 L512 126 Q475 125 473 115 Q470 105 509 92 L503 69Z',
    arms:[
      [[[653,311],[650,510],'M647 287 L661 287 L674 298 L676 317 L670 335 L660 351 L659 406 L656 462 L660 483 L661 507 L655 521 L642 523 L634 511 L636 474 L636 404 L641 350 L641 319Z'],[[650,510],[711,666],'M638 496 L654 496 L666 513 L681 542 L691 572 L706 610 L723 645 L725 664 L710 678 L696 678 L687 657 L685 639 L670 614 L658 579 L645 553 L635 529Z'],[[711,666],[712,733],'M692 652 L714 650 L724 659 L724 672 L732 694 L736 715 L733 741 L722 759 L705 774 L690 770 L686 763 L691 751 L708 743 L714 726 L708 708 L704 724 L702 737 L694 735 L695 713 L696 695 L699 680 L689 668Z','M711 718 L719 720 L731 715 L736 723 L733 741 L722 759 L705 774 L690 770 L686 763 L691 751 L708 743Z']],
      [[[461,306],[412,492],'M431 280 L446 267 L464 263 L483 268 L494 286 L501 310 L495 334 L483 354 L474 357 L456 389 L447 427 L438 461 L427 472 L434 491 L427 510 L410 518 L396 507 L393 489 L403 471 L409 441 L417 414 L421 379 L426 351 L425 329 L422 308Z'],[[412,492],[429,680],'M404 479 L420 478 L433 493 L431 520 L439 547 L446 612 L447 645 L453 659 L454 683 L445 695 L420 696 L411 682 L409 664 L412 641 L409 588 L404 555 L397 530 L398 511Z'],[[429,680],[451,746],'M414 662 L444 664 L454 680 L459 697 L469 713 L478 736 L478 757 L469 763 L475 785 L471 797 L460 797 L440 784 L428 763 L418 745 L418 717 L419 698 L411 682Z','M423 732 L450 729 L462 738 L471 756 L471 771 L475 785 L471 797 L459 794 L441 783 L429 763Z']]
    ],
    legs:[
      [[[614,617],[586,898],'M584 627 L610 605 L645 614 L650 644 L634 732 L622 812 L610 866 L604 885 L610 903 L595 926 L567 929 L559 914 L560 888 L572 858 L580 799 L580 734Z'],[[586,898],[574,1241],'M564 887 L579 876 L600 880 L611 900 L608 927 L595 969 L596 1032 L591 1102 L591 1182 L589 1222 L583 1244 L561 1255 L548 1237 L549 1207 L554 1141 L554 1049 L551 987 L558 950 L559 929 L556 915Z'],[[600,1309],'M547 1225 L570 1217 L589 1227 L601 1248 L626 1268 L655 1283 L668 1293 L674 1304 L667 1311 L623 1311 L575 1300 L541 1293 L541 1275 L545 1253Z']],
      [[[543,603],[511,898],'M515 604 L544 589 L566 608 L575 635 L565 703 L550 781 L535 857 L525 876 L535 891 L533 912 L519 932 L497 930 L488 916 L490 894 L498 866 L496 832 L498 780 L503 704Z'],[[511,898],[479,1261],'M491 885 L512 873 L527 879 L535 900 L530 925 L517 954 L521 977 L523 1000 L513 1059 L504 1135 L500 1191 L497 1235 L491 1265 L465 1271 L453 1251 L458 1225 L465 1177 L469 1106 L474 1046 L472 994 L473 973 L486 955 L485 926 L487 904Z'],[[490,1349],'M455 1243 L476 1234 L492 1241 L499 1261 L504 1282 L515 1304 L526 1329 L527 1340 L518 1350 L504 1353 L482 1348 L465 1337 L453 1321 L451 1304 L453 1276Z']]
    ]
  },
  tank:{
    bulk:.107,limb:.099, head:[568,177,.109,.111],
    neck:[[570,218],[581,265],238,252,'M430 202 L511 206 L566 216 L647 224 L704 230 L729 245 L739 262 L720 275 L680 269 L613 268 L568 272 L525 261 L485 250 L461 237 L433 229Z'],
    shell:[[560,646],'M297 216 L323 214 L356 218 L394 225 L431 237 L490 243 L525 252 L597 255 L669 247 L724 253 L751 233 L793 230 L849 242 L886 246 L909 267 L924 314 L919 379 L910 433 L894 473 L875 506 L842 552 L802 570 L765 578 L737 602 L712 612 L726 642 L717 690 L695 728 L661 754 L606 759 L545 752 L493 740 L430 719 L399 679 L389 646 L416 615 L420 595 L399 580 L382 553 L329 542 L305 516 L285 455 L274 411 L276 362 L282 317 L280 279Z'],
    maskHead:'M339 165 L380 135 L423 113 L454 100 L482 94 L486 90 L515 89 L521 98 L558 94 L616 96 L700 106 L735 112 L770 143 L803 177 L808 196 L772 205 L768 226 L745 240 L689 248 L610 238 L560 236 L507 236 L463 222 L421 213 L390 198 L340 189Z',
    arms:[
      [[[925,355],[949,557],'M884 255 L920 261 L948 274 L982 296 L998 324 L1006 370 L1004 407 L979 435 L968 465 L975 492 L984 526 L972 557 L949 572 L934 568 L921 550 L921 521 L914 475 L907 448 L899 426 L897 389 L892 359Z'],[[949,557],[1012,735],'M925 526 L955 511 L979 518 L1016 531 L1035 563 L1044 595 L1063 661 L1067 692 L1060 711 L1042 736 L1012 749 L980 751 L961 728 L950 692 L923 662 L885 652 L864 616 L868 581 L895 550Z'],[[1012,735],[1008,848],'M979 714 L1036 710 L1055 727 L1064 771 L1065 820 L1055 849 L1039 875 L1009 901 L978 914 L955 914 L939 905 L937 889 L951 877 L933 870 L937 858 L953 851 L973 858 L992 847 L999 829 L979 831 L964 839 L947 832 L942 814 L956 779 L973 754Z','M972 850 L989 847 L1001 831 L1022 829 L1050 842 L1039 875 L1009 901 L978 914 L955 914 L940 906 L937 889 L950 876 L934 871 L937 858 L954 852Z']],
      [[[243,326],[138,534],'M65 374 L73 329 L87 272 L108 247 L155 224 L194 217 L229 223 L265 217 L298 237 L323 274 L337 322 L335 384 L304 418 L283 431 L260 433 L237 452 L214 487 L205 511 L181 539 L143 554 L102 533 L79 508 L87 461 L99 422 L68 417Z'],[[138,534],[167,747],'M113 503 L157 499 L191 509 L221 521 L243 550 L256 576 L260 613 L245 656 L242 688 L222 728 L193 749 L159 765 L119 768 L82 749 L44 713 L35 682 L27 641 L32 590 L44 561 L65 535 L90 518Z'],[[167,747],[212,869],'M102 728 L144 719 L194 723 L219 731 L247 737 L275 764 L291 785 L309 818 L312 835 L305 845 L292 842 L280 824 L261 800 L243 785 L247 818 L263 850 L286 876 L304 900 L302 919 L289 928 L270 932 L246 941 L224 941 L201 934 L175 920 L157 899 L140 872 L127 835 L116 797Z','M139 847 L179 839 L211 847 L232 852 L263 850 L286 876 L304 900 L302 919 L289 928 L270 932 L244 941 L223 939 L198 930 L175 920 L157 899Z']]
    ],
    legs:[
      [[[747,676],[713,872],'M681 633 L727 615 L760 621 L789 650 L796 683 L808 756 L811 778 L829 789 L844 807 L849 850 L834 881 L805 913 L761 927 L726 928 L693 915 L658 885 L648 858 L652 825 L670 795 L670 751 L674 710Z'],[[713,872],[721,1138],'M664 826 L693 807 L721 811 L750 838 L784 851 L801 884 L804 930 L810 1004 L821 1074 L814 1110 L795 1140 L772 1155 L724 1157 L691 1150 L660 1134 L644 1111 L638 1095 L637 1043 L632 989 L621 961 L624 921 L635 886Z'],[[759,1242],'M624 1130 L657 1118 L696 1123 L731 1115 L769 1099 L811 1104 L843 1128 L886 1164 L916 1194 L923 1233 L910 1246 L864 1248 L747 1244 L690 1231 L630 1229 L607 1221 L613 1174Z']],
      [[[438,676],[397,864],'M360 628 L379 604 L415 602 L466 619 L494 649 L511 703 L508 749 L527 773 L530 807 L519 867 L494 918 L452 941 L410 927 L374 902 L349 880 L343 844 L347 807 L353 769 L366 729 L350 701 L342 672Z'],[[397,864],[381,1130],'M356 824 L383 806 L411 810 L434 835 L466 862 L480 887 L495 925 L496 959 L486 1004 L474 1046 L465 1098 L462 1132 L441 1154 L399 1161 L356 1156 L320 1142 L295 1129 L289 1104 L294 1062 L284 1049 L286 1010 L298 969 L305 938 L330 908 L342 879Z'],[[373,1287],'M272 1139 L311 1137 L352 1127 L400 1126 L440 1135 L470 1152 L488 1197 L497 1237 L500 1279 L483 1291 L336 1291 L272 1280 L247 1257 L248 1220 L257 1183Z']]
    ]
  },
  zip:{
    bulk:.099,limb:.084, head:[533,285,.081,.079], nativeFacing:-1,
    neck:[[520,408],[528,462],418,420,'M439 412 L490 398 L552 393 L582 395 L607 403 L604 422 L588 446 L565 467 L528 479 L497 479 L469 467 L453 447 L443 431Z'],
    shell:[[531,730],'M400 458 L421 437 L448 411 L492 414 L523 399 L566 393 L611 397 L653 409 L673 435 L674 482 L672 524 L661 577 L666 599 L691 611 L712 618 L725 645 L731 688 L723 720 L709 738 L671 746 L647 741 L626 759 L591 766 L546 761 L508 745 L481 719 L463 699 L452 665 L434 614 L426 574 L423 540 L416 508Z'],
    maskHead:'M333 234 Q348 171 406 125 Q479 72 575 78 Q656 76 703 114 L741 149 L763 108 L797 68 L841 36 L850 35 L843 56 L828 95 L798 109 L777 135 L758 180 L797 158 L839 145 L849 143 L840 160 L831 173 L801 177 L776 190 L762 221 L758 246 L759 285 L745 316 L725 332 L710 350 L699 369 L677 385 L633 401 L602 411 L567 427 L519 433 L473 437 L432 431 L397 416 L372 392 L351 369 L337 337 L331 312 L328 271Z',
    arms:[
      [[[672,464],[788,592],'M656 416 L670 409 L695 408 L719 419 L739 438 L748 467 L745 489 L731 502 L750 525 L769 551 L781 566 L795 568 L812 586 L814 602 L804 617 L789 619 L773 606 L762 587 L750 566 L721 537 L702 508 L683 496 L665 481 L652 455Z'],[[788,592],[848,727],'M771 576 L796 569 L817 575 L831 590 L844 607 L854 638 L859 665 L869 688 L870 704 L857 728 L839 736 L824 718 L819 694 L809 663 L792 635 L780 613 L770 600Z'],[[848,727],[832,800],'M833 709 L851 707 L871 720 L878 744 L877 777 L871 801 L858 824 L839 843 L817 853 L802 848 L799 839 L807 830 L824 815 L838 793 L839 774 L829 777 L817 794 L802 800 L792 795 L791 782 L801 762 L816 747 L825 729Z','M815 813 L836 793 L844 782 L861 792 L869 806 L855 830 L837 846 L817 853 L800 849 L799 839L808 829Z']],
      [[[403,481],[360,611],'M369 444 L391 436 L409 438 L426 454 L427 478 L415 515 L403 541 L389 573 L383 592 L388 606 L383 623 L370 635 L351 634 L342 623 L340 607 L351 595 L361 577 L366 548 L377 518 L363 513 L354 491 L356 467Z'],[[360,611],[281,707],'M344 597 L366 596 L384 602 L389 616 L367 635 L350 657 L329 678 L319 693 L302 708 L285 723 L270 719 L268 705 L280 685 L293 667 L306 646 L327 627Z'],[[281,707],[254,779],'M283 697 L294 707 L293 722 L298 750 L300 772 L296 785 L288 784 L281 775 L280 758 L274 754 L266 765 L258 776 L263 791 L277 804 L279 816 L269 821 L265 833 L251 827 L237 813 L228 798 L222 779 L226 759 L236 738 L247 725 L261 718Z','M236 762 L253 759 L258 776 L263 791 L277 804 L278 814 L269 821 L265 833 L251 827 L237 813 L228 798 L222 779Z']]
    ],
    legs:[
      [[[629,732],[690,910],'M606 700 L627 700 L644 710 L660 736 L677 763 L677 794 L682 814 L690 837 L702 869 L713 892 L723 907 L719 927 L704 942 L683 945 L667 933 L659 909 L657 889 L649 868 L640 848 L625 818 L614 793 L606 759Z'],[[690,910],[754,1162],'M661 895 L679 877 L700 878 L721 892 L731 924 L726 953 L735 992 L742 1036 L746 1080 L758 1116 L773 1135 L783 1155 L780 1175 L767 1194 L745 1196 L730 1175 L722 1149 L727 1126 L720 1088 L704 1044 L690 1003 L682 966 L674 941 L661 922Z'],[[792,1287],'M742 1155 L765 1153 L786 1179 L803 1200 L816 1207 L826 1231 L842 1257 L845 1276 L835 1286 L800 1290 L770 1286 L747 1272 L733 1257 L721 1238 L722 1221 L731 1200 L727 1182Z']],
      [[[483,736],[387,893],'M469 704 L490 704 L504 718 L501 739 L485 771 L465 799 L450 825 L434 848 L419 877 L419 896 L410 914 L391 922 L372 916 L357 901 L354 879 L360 862 L374 852 L387 835 L400 808 L413 786 L424 760 L445 731Z'],[[387,893],[399,1101],'M361 876 L382 856 L402 857 L420 873 L424 898 L421 928 L434 954 L437 973 L429 1007 L418 1049 L419 1068 L428 1089 L423 1114 L407 1129 L385 1133 L368 1119 L365 1104 L371 1083 L382 1060 L388 1039 L381 1007 L374 975 L367 942 L354 918 L351 894Z'],[[340,1202],'M371 1094 L391 1091 L413 1109 L424 1134 L425 1153 L409 1172 L385 1186 L345 1199 L314 1205 L278 1204 L258 1197 L255 1185 L274 1168 L297 1152 L323 1139 L345 1121Z']]
    ]
  }
};
const W=1122,H=1402,NS='http://www.w3.org/2000/svg';
const clipsOf=c=>[c.maskHead,c.shell[1],c.neck[4],...c.arms.flatMap(b=>b.flatMap(v=>v.slice(2))),...c.legs.flatMap(b=>b.map(v=>v.at(-1)))];
const assets=new WeakMap();
function add(parent,tag,attrs={}){
  const el=parent.ownerDocument.createElementNS(NS,tag);
  for(const [k,v] of Object.entries(attrs))el.setAttribute(k,String(v));
  parent.append(el);return el;
}
export function courierPhotoSource(name){
  return Object.hasOwn(registration,name)?new URL('../assets/photoreal-courier/'+name+'-concept.png',import.meta.url).href:null;
}
export function inspectCourierPhoto(name){
  const c=registration[name];
  return c?{width:W,height:H,parts:clipsOf(c).length,allClipped:clipsOf(c).every(d=>d.startsWith('M')&&d.endsWith('Z'))}:null;
}
function preload(doc,name,href){
  let state=assets.get(doc);
  if(!state){state=new Map();assets.set(doc,state);}
  if(!state.has(name))state.set(name,new Promise(resolve=>{
    const Image=doc.defaultView?.Image;
    if(typeof Image!=='function'){resolve(false);return;}
    const img=new Image();
    img.onload=()=>resolve(img.naturalWidth===W&&img.naturalHeight===H);
    img.onerror=()=>resolve(false);
    img.src=href;
  }));
  return state.get(name);
}
const angle=(a,b)=>Math.atan2(b.y-a.y,b.x-a.x)*180/Math.PI;
const dist=(a,b)=>Math.hypot(b.x-a.x,b.y-a.y);
const pt=([x,y])=>({x,y});
const unit=(x,y)=>{const n=Math.max(.001,Math.hypot(x,y));return {x:x/n,y:y/n};};
const smooth01=t=>{t=Math.max(0,Math.min(1,t));return t*t*(3-2*t);};
const blend=(a,b,t)=>a+(b-a)*t;
const armRange={bolt:[46,9,27,6.5],reginald:[58,11,38,6],tank:[57,9,29,8.5],zip:[43,7,24,5.6]};
// A painted courier has longer, more literal cuffs than the backup vector art.
// Solve its shoulder/elbow/wrist in projected space without moving a single
// authored pinch, wipe, stumble, tap or feeder contact. Once no longer engaged
// at the counter, the loose arms hang and swing with the opposing feet.
export function courierPhotoArmPose(f,i){
  const scale=f.scale??1;
  const [reach,fold,drop,palm]=armRange[f.courier].map(x=>x*scale);
  const {body:b,progress:t}=f,{x:sx,y:sy}=b.shoulders[i],authored=f.hands[i];
  const tapping=f.courier==='bolt'&&f.variant==='funny-b';
  const rest=smooth01((t-(tapping?.728:.645))/(tapping?.037:.072));
  const swing=t>.765?Math.max(-8,Math.min(8,(f.feet[1-i].x-b.hip.x-(i?-5:5))*.54)):0;
  const hand={...authored,x:blend(authored.x,sx+(i?2.5:-2.5)+1.1*b.facing+swing,rest),y:blend(authored.y,sy+drop-Math.abs(swing)*.16,rest)};
  const hang=unit((1-rest)*.91+rest*(.16*b.facing+swing*.024),blend(.18,.98,rest));
  const wrist={x:hand.x-hang.x*palm,y:hand.y-hang.y*palm};
  const dx=wrist.x-sx,dy=wrist.y-sy,len=Math.hypot(dx,dy),n=unit(dx,dy);
  const weight=.52;
  const bend=blend(Math.min(fold,len*.32)*smooth01((reach-len)/16),2.1,rest);
  const foldDirection=blend(1,b.facing,rest);
  const elbow={x:sx+dx*weight-n.y*bend*foldDirection,y:sy+dy*weight+n.x*bend*foldDirection};
  return {shoulder:{x:sx,y:sy},elbow,wrist,hand};
}
export function courierPhotoHeadFacing(f){
  const {body:b}=f;
  const glance=f.courier==='zip'&&f.variant==='funny-b'?Math.max(0,-b.look):0;
  return {direction:b.facing<0||glance>.66?-1:1,glance};
}
function fitLink(el,a,b,p0,p1,width){
  const from=pt(p0),to=pt(p1);
  const longitudinal=Math.max(.01,dist(a,b)/dist(from,to));
  el.setAttribute('transform','translate('+a.x+' '+a.y+') rotate('+angle(a,b)+') scale('+longitudinal+' '+width+') rotate('+(-angle(from,to))+') translate('+(-from.x)+' '+(-from.y)+')');
}
function fitPlate(el,to,from,rs,sx,sy){
  el.setAttribute('transform','translate('+to.x+' '+to.y+') rotate('+rs+') scale('+sx+' '+sy+') translate('+(-from[0])+' '+(-from[1])+')');
}
export function mountCourierPhoto({actor,overlay,defs,id,courier,beforeNear,fallbackRear,fallbackNear}){
  const c=registration[courier],src=courierPhotoSource(courier);
  // Node-side geometry fixtures need no DOM image API.
  if(!c || typeof actor.ownerDocument.defaultView?.Image!=='function')return {sample(){},dispose(){}};
  let disposed=false,ready=false;
  const rear=add(actor,'g',{'data-courier-photoreal':'rear',display:'none'});
  const front=add(overlay,'g',{'data-courier-photoreal':'near',display:'none'});
  if(beforeNear)overlay.insertBefore(front,beforeNear);
  const images=[];
  function finish(ok){
    if(disposed)return;
    ready=ok;
    for(const el of [actor,overlay])el.setAttribute('data-courier-sprite',ok?'ready':'fallback');
    for(const el of [rear,front])el.setAttribute('display',ok?'inline':'none');
    for(const el of [...fallbackRear,...fallbackNear])el.setAttribute('visibility',ok?'hidden':'visible');
  }
  function piece(parent,key,d,clipRule='nonzero'){
    const clipId=id+'-photo-'+key,clip=add(defs,'clipPath',{id:clipId,clipPathUnits:'userSpaceOnUse'});
    add(clip,'path',{d,'clip-rule':clipRule});
    const mover=add(parent,'g',{'data-photoreal-motion':key});
    const img=add(mover,'image',{x:0,y:0,width:W,height:H,preserveAspectRatio:'none',
      'clip-path':'url(#'+clipId+')','data-photoreal-part':key});
    images.push(img);
    return mover;
  }
  const legs=c.legs.map((b,i)=>b.map((v,j)=>piece(rear,'leg-'+i+'-'+j,v.at(-1))));
  function arm(parent,b,i){
    const upper=piece(parent,'arm-'+i+'-top',b[0][2]),lower=piece(parent,'arm-'+i+'-lower',b[1][2]);
    const hand=add(parent,'g',{'data-photoreal-grip':i===0?'far':'near'});
    const palm=piece(hand,'arm-'+i+'-palm',b[2][2]+' '+b[2][3],'evenodd');
    // Reglue the original fingers to the wrist in transmission mode, then
    // make their separate cap open a few pixels when the rollers take over.
    const digits=piece(hand,'arm-'+i+'-digits',b[2][3]);
    return {upper,lower,hand,palm,digits};
  }
  const farArm=arm(rear,c.arms[0],0);
  const body=piece(rear,'shell',c.shell[1]);
  const collar=piece(rear,'neck',c.neck[4]);
  const head=piece(rear,'head',c.maskHead);
  const arms=[farArm,arm(front,c.arms[1],1)];
  actor.setAttribute('data-courier-sprite','loading');overlay.setAttribute('data-courier-sprite','loading');
  preload(actor.ownerDocument,courier,src).then(ok=>{
    if(disposed)return;
    if(!ok){finish(false);return;}
    for(const img of images){
      img.addEventListener('error',()=>finish(false),{once:true});
      img.setAttribute('href',src);
    }
    finish(true);
  });
  // Rendering-only: all world coordinates and paper authority still come
  // from receiving-couriers.mjs. No material code can advance a receipt.
  function sample({frame:f,joints,frontFacing,floorY}){
    const {body:b}=f,scale=f.scale??1;
    const direction=b.facing>=0?1:-1;
    for(let i=0;i<2;i++){
      const leg=c.legs[i],armSource=c.arms[i],l=legs[i],a=arms[i],j=joints[i];
      const foot=f.feet[i],arm=courierPhotoArmPose(f,i),hand=arm.hand;
      // Keep the projected feet fixed and shorten the in-place knee arc;
      // the photo silhouettes should stand up, not crouch against the desk.
      const strideLift=Math.max(...f.feet.map((foot,index)=>floorY-(index===0?3:0)-foot.y));
      const vs=.35+.39*Math.max(0,Math.min(1,strideLift/7));
      const mid={x:(b.hips[i].x+j.ankle.x)/2,y:(b.hips[i].y+j.ankle.y)/2};
      const knee={x:mid.x+(j.knee.x-mid.x)*vs,y:mid.y+(j.knee.y-mid.y)*vs};
      fitLink(l[0],b.hips[i],knee,leg[0][0],leg[0][1],c.limb*.91*scale);
      fitLink(l[1],knee,j.ankle,leg[1][0],leg[1][1],c.limb*.86*scale);
      fitPlate(l[2],foot,leg[2][0],foot.angle,direction*c.limb*scale*(.94+.06*frontFacing)*(courier==='tank'?.83:1),c.limb*.86*scale);
      l[2].setAttribute('data-photo-planted',String(foot.planted));
      fitLink(a.upper,arm.shoulder,arm.elbow,armSource[0][0],armSource[0][1],c.limb*scale);
      fitLink(a.lower,arm.elbow,arm.wrist,armSource[1][0],armSource[1][1],c.limb*scale);
      fitLink(a.palm,arm.wrist,hand,armSource[2][0],armSource[2][1],c.limb*.88*scale);
      fitLink(a.digits,arm.wrist,hand,armSource[2][0],armSource[2][1],c.limb*.88*scale);
      // Derive the release from the authoritative presentation time, so
      // replay/scrubbing never holds fabric over a page already in the rollers.
      const clothHeld=i===1&&f.cloth;
      const open=hand.pinch?hand.delicate*.38:clothHeld?.13:
        f.progress>=.62?Math.max(0,Math.min(1,(f.progress-.62)/.022))*(1-.48*smooth01((f.progress-.71)/.06)):1;
      const [x,y]=armSource[2][1];
      const pad=a.digits.lastElementChild;
      pad.setAttribute('transform','translate('+((i?1:-1)*open*14)+' '+(open*9)+') rotate('+((i?1:-1)*open*19)+' '+x+' '+y+')');
      a.hand.setAttribute('data-photo-pinch',String(hand.pinch));
      a.hand.setAttribute('data-photo-grasp',hand.pinch?'paper':clothHeld?'cloth':'open');
    }
    const h=c.head, headFacing=courierPhotoHeadFacing(f), yaw=1-.22*frontFacing-.12*headFacing.glance;
    const bodyAt={x:b.hip.x+1.5*b.facing,y:b.hip.y},headAt={x:b.head.x+3*b.facing,y:b.head.y};
    const [neckA,neckB,headBase,collarTop]=c.neck;
    const low={x:bodyAt.x+(neckB[0]-c.shell[0][0])*c.bulk*scale,y:bodyAt.y+(collarTop-c.shell[0][1])*c.bulk*scale+1.6};
    const high={x:headAt.x,y:headAt.y+(headBase-h[1])*h[3]*scale-2.0};
    fitPlate(body,bodyAt,c.shell[0],b.lean,c.bulk*scale*(.92+.08*frontFacing),c.bulk*scale);
    fitLink(collar,high,low,neckA,neckB,c.bulk*.83*scale);
    fitPlate(head,headAt,h,b.headAngle-3*b.facing,(c.nativeFacing??1)*headFacing.direction*h[2]*yaw*scale,h[3]*scale);
    head.setAttribute('data-photo-head-facing',String(headFacing.direction));
    if(ready)rear.setAttribute('data-photo-facing',String(direction));
  }
  return {sample,dispose(){disposed=true;}};
}
