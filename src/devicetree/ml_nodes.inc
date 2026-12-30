
		rpmhpd_ml: power-controller-ml {
			compatible = "qcom,sm8450-rpmhpd";
			#power-domain-cells = <0x01>;
			operating-points-v2 = <&rpmhpd_opp_table_ml>;

			rpmhpd_opp_table_ml: opp-table {
				compatible = "operating-points-v2";

				opp1 {
					opp-level = <0x10>;
				};

				rpmhpd_opp_l30: opp2 {
					opp-level = <0x30>;
				};

				rpmhpd_opp_l38: opp3 {
					opp-level = <0x38>;
				};

				rpmhpd_opp_l40: opp4 {
					opp-level = <0x40>;
				};

				opp5 {
					opp-level = <0x50>;
				};

				rpmhpd_opp_l80: opp6 {
					opp-level = <0x80>;
				};

				opp7 {
					opp-level = <0x90>;
				};

				rpmhpd_opp_lc0: opp8 {
					opp-level = <0xc0>;
				};

				opp9 {
					opp-level = <0xe0>;
				};

				rpmhpd_opp_l100: opp10 {
					opp-level = <0x100>;
				};

				opp11 {
					opp-level = <0x140>;
				};

				opp12 {
					opp-level = <0x150>;
				};

				opp13 {
					opp-level = <0x180>;
				};

				opp14 {
					opp-level = <0x1a0>;
				};
			};
		};

