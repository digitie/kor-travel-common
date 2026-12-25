// 이 파일은 tokens.css에서 생성된다. 직접 수정하지 않는다.
export const tokens = {
  "$schema": "https://www.designtokens.org/schemas/2025.10/format.json",
  "$description": "kor-travel-common의 --kt-* 디자인 토큰. 값의 정본은 tokens.css이다.",
  "$extensions": {
    "kor-travel-common": {
      "profiles": {
        "admin": {
          "description": "공용 admin 밀도 프로필",
          "radius": {
            "control": "{radius.control}",
            "panel": "{radius.panel}"
          },
          "controlHeight": {
            "default": "{control.h}",
            "small": "{control.h-sm}"
          },
          "body": "sm",
          "typeScale": [
            "2xs",
            "xs",
            "sm",
            "md",
            "lg",
            "xl",
            "2xl"
          ]
        },
        "consumer": {
          "description": "의미 이름만 common이 제공하며 값과 밀도는 소비자가 소유한다.",
          "ownedBy": "consumer",
          "semanticGroups": [
            "surface",
            "text",
            "brand",
            "status",
            "font"
          ]
        }
      }
    }
  },
  "surface": {
    "page": {
      "$type": "color",
      "$value": {
        "colorSpace": "oklch",
        "components": [
          0.978,
          0.003,
          128
        ]
      },
      "$extensions": {
        "kor-travel-common": {
          "dark": {
            "colorSpace": "oklch",
            "components": [
              0.19,
              0.006,
              150
            ]
          }
        }
      }
    },
    "subtle": {
      "$type": "color",
      "$value": {
        "colorSpace": "oklch",
        "components": [
          0.967,
          0.006,
          138
        ]
      },
      "$extensions": {
        "kor-travel-common": {
          "dark": {
            "colorSpace": "oklch",
            "components": [
              0.24,
              0.008,
              145
            ]
          }
        }
      }
    },
    "muted": {
      "$type": "color",
      "$value": {
        "colorSpace": "oklch",
        "components": [
          0.925,
          0.01,
          141
        ]
      },
      "$extensions": {
        "kor-travel-common": {
          "dark": {
            "colorSpace": "oklch",
            "components": [
              0.31,
              0.012,
              145
            ]
          }
        }
      }
    },
    "card": {
      "$type": "color",
      "$value": {
        "colorSpace": "oklch",
        "components": [
          0.992,
          0.002,
          140
        ]
      },
      "$extensions": {
        "kor-travel-common": {
          "dark": {
            "colorSpace": "oklch",
            "components": [
              0.23,
              0.007,
              145
            ]
          }
        }
      }
    }
  },
  "text": {
    "primary": {
      "$type": "color",
      "$value": {
        "colorSpace": "oklch",
        "components": [
          0.3,
          0.006,
          157
        ]
      },
      "$extensions": {
        "kor-travel-common": {
          "dark": {
            "colorSpace": "oklch",
            "components": [
              0.93,
              0.006,
              155
            ]
          }
        }
      }
    },
    "secondary": {
      "$type": "color",
      "$value": {
        "colorSpace": "oklch",
        "components": [
          0.48,
          0.012,
          159
        ]
      },
      "$extensions": {
        "kor-travel-common": {
          "dark": {
            "colorSpace": "oklch",
            "components": [
              0.78,
              0.01,
              155
            ]
          }
        }
      }
    },
    "tertiary": {
      "$type": "color",
      "$value": {
        "colorSpace": "oklch",
        "components": [
          0.54,
          0.012,
          154
        ]
      },
      "$extensions": {
        "kor-travel-common": {
          "dark": {
            "colorSpace": "oklch",
            "components": [
              0.68,
              0.012,
              155
            ]
          }
        }
      }
    },
    "disabled": {
      "$type": "color",
      "$value": {
        "colorSpace": "oklch",
        "components": [
          0.79,
          0.012,
          154
        ]
      },
      "$extensions": {
        "kor-travel-common": {
          "dark": {
            "colorSpace": "oklch",
            "components": [
              0.52,
              0.012,
              155
            ]
          }
        }
      }
    },
    "strong": {
      "$type": "color",
      "$value": "{text.primary}",
      "$extensions": {
        "kor-travel-common": {
          "dark": {
            "colorSpace": "oklch",
            "components": [
              0.93,
              0.006,
              155
            ]
          }
        }
      }
    }
  },
  "icon": {
    "$root": {
      "$type": "color",
      "$value": "{text.tertiary}",
      "$extensions": {
        "kor-travel-common": {
          "dark": {
            "colorSpace": "oklch",
            "components": [
              0.7,
              0.01,
              155
            ]
          }
        }
      }
    }
  },
  "border": {
    "$root": {
      "$type": "color",
      "$value": "{surface.muted}",
      "$extensions": {
        "kor-travel-common": {
          "dark": {
            "colorSpace": "oklch",
            "components": [
              0.31,
              0.012,
              145
            ]
          }
        }
      }
    }
  },
  "control": {
    "line": {
      "$type": "color",
      "$value": {
        "colorSpace": "oklch",
        "components": [
          0.61,
          0.012,
          145
        ]
      },
      "$extensions": {
        "kor-travel-common": {
          "dark": {
            "colorSpace": "oklch",
            "components": [
              0.58,
              0.012,
              145
            ]
          }
        }
      }
    },
    "h": {
      "$type": "dimension",
      "$value": {
        "value": 2.25,
        "unit": "rem"
      },
      "$extensions": {
        "kor-travel-common": {
          "dark": {
            "value": 2.25,
            "unit": "rem"
          }
        }
      }
    },
    "h-sm": {
      "$type": "dimension",
      "$value": {
        "value": 1.875,
        "unit": "rem"
      },
      "$extensions": {
        "kor-travel-common": {
          "dark": {
            "value": 1.875,
            "unit": "rem"
          }
        }
      }
    }
  },
  "brand": {
    "$root": {
      "$type": "color",
      "$value": {
        "colorSpace": "oklch",
        "components": [
          0.514,
          0.081,
          169
        ]
      },
      "$extensions": {
        "kor-travel-common": {
          "dark": {
            "colorSpace": "oklch",
            "components": [
              0.76,
              0.085,
              169
            ]
          }
        }
      }
    },
    "hover": {
      "$type": "color",
      "$value": {
        "colorSpace": "oklch",
        "components": [
          0.46,
          0.085,
          169
        ]
      },
      "$extensions": {
        "kor-travel-common": {
          "dark": {
            "colorSpace": "oklch",
            "components": [
              0.81,
              0.085,
              169
            ]
          }
        }
      }
    },
    "tint": {
      "$type": "color",
      "$value": {
        "colorSpace": "oklch",
        "components": [
          0.952,
          0.013,
          172
        ]
      },
      "$extensions": {
        "kor-travel-common": {
          "dark": {
            "colorSpace": "oklch",
            "components": [
              0.31,
              0.035,
              169
            ]
          }
        }
      }
    },
    "foreground": {
      "$type": "color",
      "$value": {
        "colorSpace": "oklch",
        "components": [
          0.99,
          0.002,
          140
        ]
      },
      "$extensions": {
        "kor-travel-common": {
          "dark": {
            "colorSpace": "oklch",
            "components": [
              0.2,
              0.02,
              165
            ]
          }
        }
      }
    }
  },
  "focus": {
    "$root": {
      "$type": "color",
      "$value": {
        "colorSpace": "oklch",
        "components": [
          0.45,
          0.09,
          169
        ]
      },
      "$extensions": {
        "kor-travel-common": {
          "dark": {
            "colorSpace": "oklch",
            "components": [
              0.8,
              0.09,
              169
            ]
          }
        }
      }
    }
  },
  "success": {
    "$root": {
      "$type": "color",
      "$value": {
        "colorSpace": "oklch",
        "components": [
          0.469,
          0.087,
          149
        ]
      },
      "$extensions": {
        "kor-travel-common": {
          "dark": {
            "colorSpace": "oklch",
            "components": [
              0.75,
              0.09,
              149
            ]
          }
        }
      }
    },
    "tint": {
      "$type": "color",
      "$value": {
        "colorSpace": "oklch",
        "components": [
          0.95,
          0.03,
          150
        ]
      },
      "$extensions": {
        "kor-travel-common": {
          "dark": {
            "colorSpace": "oklch",
            "components": [
              0.28,
              0.04,
              150
            ]
          }
        }
      }
    }
  },
  "warning": {
    "$root": {
      "$type": "color",
      "$value": {
        "colorSpace": "oklch",
        "components": [
          0.509,
          0.103,
          71
        ]
      },
      "$extensions": {
        "kor-travel-common": {
          "dark": {
            "colorSpace": "oklch",
            "components": [
              0.77,
              0.12,
              75
            ]
          }
        }
      }
    },
    "tint": {
      "$type": "color",
      "$value": {
        "colorSpace": "oklch",
        "components": [
          0.96,
          0.035,
          80
        ]
      },
      "$extensions": {
        "kor-travel-common": {
          "dark": {
            "colorSpace": "oklch",
            "components": [
              0.3,
              0.045,
              80
            ]
          }
        }
      }
    }
  },
  "info": {
    "$root": {
      "$type": "color",
      "$value": {
        "colorSpace": "oklch",
        "components": [
          0.5,
          0.16,
          258
        ]
      },
      "$extensions": {
        "kor-travel-common": {
          "dark": {
            "colorSpace": "oklch",
            "components": [
              0.75,
              0.11,
              258
            ]
          }
        }
      }
    },
    "tint": {
      "$type": "color",
      "$value": {
        "colorSpace": "oklch",
        "components": [
          0.955,
          0.025,
          255
        ]
      },
      "$extensions": {
        "kor-travel-common": {
          "dark": {
            "colorSpace": "oklch",
            "components": [
              0.3,
              0.05,
              258
            ]
          }
        }
      }
    }
  },
  "destructive": {
    "$root": {
      "$type": "color",
      "$value": {
        "colorSpace": "oklch",
        "components": [
          0.514,
          0.167,
          27
        ]
      },
      "$extensions": {
        "kor-travel-common": {
          "dark": {
            "colorSpace": "oklch",
            "components": [
              0.72,
              0.14,
              27
            ]
          }
        }
      }
    },
    "tint": {
      "$type": "color",
      "$value": {
        "colorSpace": "oklch",
        "components": [
          0.96,
          0.03,
          25
        ]
      },
      "$extensions": {
        "kor-travel-common": {
          "dark": {
            "colorSpace": "oklch",
            "components": [
              0.3,
              0.06,
              27
            ]
          }
        }
      }
    }
  },
  "overlay": {
    "$root": {
      "$type": "color",
      "$value": {
        "colorSpace": "oklch",
        "components": [
          0.3,
          0.006,
          157
        ],
        "alpha": 0.45
      },
      "$extensions": {
        "kor-travel-common": {
          "dark": {
            "colorSpace": "oklch",
            "components": [
              0.1,
              0.006,
              157
            ],
            "alpha": 0.6
          }
        }
      }
    }
  },
  "map": {
    "place-size": {
      "$type": "dimension",
      "$value": {
        "value": 33,
        "unit": "px"
      }
    },
    "place-icon-size": {
      "$type": "dimension",
      "$value": {
        "value": 19.5,
        "unit": "px"
      }
    },
    "transport-size": {
      "$type": "dimension",
      "$value": {
        "value": 36,
        "unit": "px"
      }
    },
    "transport-icon-size": {
      "$type": "dimension",
      "$value": {
        "value": 21,
        "unit": "px"
      }
    },
    "cluster-size": {
      "$type": "dimension",
      "$value": {
        "value": 44,
        "unit": "px"
      }
    },
    "cluster-font-max": {
      "$type": "dimension",
      "$value": {
        "value": 13,
        "unit": "px"
      }
    },
    "cluster-text-inset": {
      "$type": "dimension",
      "$value": {
        "value": 1,
        "unit": "px"
      }
    }
  },
  "marker": {
    "p-01": {
      "$type": "color",
      "$value": {
        "colorSpace": "srgb",
        "components": [
          0.898039,
          0.223529,
          0.207843
        ],
        "hex": "#E53935"
      }
    },
    "p-01-label": {
      "$type": "color",
      "$value": {
        "colorSpace": "srgb",
        "components": [
          0,
          0,
          0
        ],
        "hex": "#000000"
      }
    },
    "p-02": {
      "$type": "color",
      "$value": {
        "colorSpace": "srgb",
        "components": [
          0.984314,
          0.54902,
          0
        ],
        "hex": "#FB8C00"
      }
    },
    "p-02-label": {
      "$type": "color",
      "$value": {
        "colorSpace": "srgb",
        "components": [
          0,
          0,
          0
        ],
        "hex": "#000000"
      }
    },
    "p-03": {
      "$type": "color",
      "$value": {
        "colorSpace": "srgb",
        "components": [
          0.992157,
          0.847059,
          0.207843
        ],
        "hex": "#FDD835"
      }
    },
    "p-03-label": {
      "$type": "color",
      "$value": {
        "colorSpace": "srgb",
        "components": [
          0.133333,
          0.133333,
          0.133333
        ],
        "hex": "#222222"
      }
    },
    "p-04": {
      "$type": "color",
      "$value": {
        "colorSpace": "srgb",
        "components": [
          0.486275,
          0.701961,
          0.258824
        ],
        "hex": "#7CB342"
      }
    },
    "p-04-label": {
      "$type": "color",
      "$value": {
        "colorSpace": "srgb",
        "components": [
          0,
          0,
          0
        ],
        "hex": "#000000"
      }
    },
    "p-05": {
      "$type": "color",
      "$value": {
        "colorSpace": "srgb",
        "components": [
          0.262745,
          0.627451,
          0.278431
        ],
        "hex": "#43A047"
      }
    },
    "p-05-label": {
      "$type": "color",
      "$value": {
        "colorSpace": "srgb",
        "components": [
          0,
          0,
          0
        ],
        "hex": "#000000"
      }
    },
    "p-06": {
      "$type": "color",
      "$value": {
        "colorSpace": "srgb",
        "components": [
          0,
          0.537255,
          0.482353
        ],
        "hex": "#00897B"
      }
    },
    "p-06-label": {
      "$type": "color",
      "$value": {
        "colorSpace": "srgb",
        "components": [
          0,
          0,
          0
        ],
        "hex": "#000000"
      }
    },
    "p-07": {
      "$type": "color",
      "$value": {
        "colorSpace": "srgb",
        "components": [
          0,
          0.67451,
          0.756863
        ],
        "hex": "#00ACC1"
      }
    },
    "p-07-label": {
      "$type": "color",
      "$value": {
        "colorSpace": "srgb",
        "components": [
          0,
          0,
          0
        ],
        "hex": "#000000"
      }
    },
    "p-08": {
      "$type": "color",
      "$value": {
        "colorSpace": "srgb",
        "components": [
          0.117647,
          0.533333,
          0.898039
        ],
        "hex": "#1E88E5"
      }
    },
    "p-08-label": {
      "$type": "color",
      "$value": {
        "colorSpace": "srgb",
        "components": [
          0,
          0,
          0
        ],
        "hex": "#000000"
      }
    },
    "p-09": {
      "$type": "color",
      "$value": {
        "colorSpace": "srgb",
        "components": [
          0.223529,
          0.286275,
          0.670588
        ],
        "hex": "#3949AB"
      }
    },
    "p-09-label": {
      "$type": "color",
      "$value": {
        "colorSpace": "srgb",
        "components": [
          1,
          1,
          1
        ],
        "hex": "#FFFFFF"
      }
    },
    "p-10": {
      "$type": "color",
      "$value": {
        "colorSpace": "srgb",
        "components": [
          0.556863,
          0.141176,
          0.666667
        ],
        "hex": "#8E24AA"
      }
    },
    "p-10-label": {
      "$type": "color",
      "$value": {
        "colorSpace": "srgb",
        "components": [
          1,
          1,
          1
        ],
        "hex": "#FFFFFF"
      }
    },
    "p-11": {
      "$type": "color",
      "$value": {
        "colorSpace": "srgb",
        "components": [
          0.847059,
          0.105882,
          0.376471
        ],
        "hex": "#D81B60"
      }
    },
    "p-11-label": {
      "$type": "color",
      "$value": {
        "colorSpace": "srgb",
        "components": [
          1,
          1,
          1
        ],
        "hex": "#FFFFFF"
      }
    },
    "p-12": {
      "$type": "color",
      "$value": {
        "colorSpace": "srgb",
        "components": [
          0.427451,
          0.298039,
          0.254902
        ],
        "hex": "#6D4C41"
      }
    },
    "p-12-label": {
      "$type": "color",
      "$value": {
        "colorSpace": "srgb",
        "components": [
          1,
          1,
          1
        ],
        "hex": "#FFFFFF"
      }
    },
    "p-13": {
      "$type": "color",
      "$value": {
        "colorSpace": "srgb",
        "components": [
          0.458824,
          0.458824,
          0.458824
        ],
        "hex": "#757575"
      }
    },
    "p-13-label": {
      "$type": "color",
      "$value": {
        "colorSpace": "srgb",
        "components": [
          1,
          1,
          1
        ],
        "hex": "#FFFFFF"
      }
    },
    "p-14": {
      "$type": "color",
      "$value": {
        "colorSpace": "srgb",
        "components": [
          0.129412,
          0.129412,
          0.129412
        ],
        "hex": "#212121"
      }
    },
    "p-14-label": {
      "$type": "color",
      "$value": {
        "colorSpace": "srgb",
        "components": [
          1,
          1,
          1
        ],
        "hex": "#FFFFFF"
      }
    },
    "p-15": {
      "$type": "color",
      "$value": {
        "colorSpace": "srgb",
        "components": [
          0.956863,
          0.317647,
          0.117647
        ],
        "hex": "#F4511E"
      }
    },
    "p-15-label": {
      "$type": "color",
      "$value": {
        "colorSpace": "srgb",
        "components": [
          0,
          0,
          0
        ],
        "hex": "#000000"
      }
    },
    "p-16": {
      "$type": "color",
      "$value": {
        "colorSpace": "srgb",
        "components": [
          0.011765,
          0.607843,
          0.898039
        ],
        "hex": "#039BE5"
      }
    },
    "p-16-label": {
      "$type": "color",
      "$value": {
        "colorSpace": "srgb",
        "components": [
          0,
          0,
          0
        ],
        "hex": "#000000"
      }
    }
  },
  "radius": {
    "control": {
      "$type": "dimension",
      "$value": {
        "value": 0.375,
        "unit": "rem"
      },
      "$extensions": {
        "kor-travel-common": {
          "dark": {
            "value": 0.375,
            "unit": "rem"
          }
        }
      }
    },
    "panel": {
      "$type": "dimension",
      "$value": {
        "value": 0.5,
        "unit": "rem"
      },
      "$extensions": {
        "kor-travel-common": {
          "dark": {
            "value": 0.5,
            "unit": "rem"
          }
        }
      }
    }
  },
  "rail": {
    "$root": {
      "$type": "dimension",
      "$value": {
        "value": 22,
        "unit": "rem"
      },
      "$extensions": {
        "kor-travel-common": {
          "dark": {
            "value": 22,
            "unit": "rem"
          }
        }
      }
    }
  },
  "duration": {
    "fast": {
      "$type": "duration",
      "$value": {
        "value": 100,
        "unit": "ms"
      },
      "$extensions": {
        "kor-travel-common": {
          "dark": {
            "value": 100,
            "unit": "ms"
          }
        }
      }
    },
    "base": {
      "$type": "duration",
      "$value": {
        "value": 150,
        "unit": "ms"
      },
      "$extensions": {
        "kor-travel-common": {
          "dark": {
            "value": 150,
            "unit": "ms"
          }
        }
      }
    }
  },
  "ease": {
    "out": {
      "$type": "cubicBezier",
      "$value": [
        0.16,
        1,
        0.3,
        1
      ],
      "$extensions": {
        "kor-travel-common": {
          "dark": [
            0.16,
            1,
            0.3,
            1
          ]
        }
      }
    },
    "in": {
      "$type": "cubicBezier",
      "$value": [
        0.7,
        0,
        0.84,
        0
      ],
      "$extensions": {
        "kor-travel-common": {
          "dark": [
            0.7,
            0,
            0.84,
            0
          ]
        }
      }
    }
  },
  "shadow": {
    "elevated": {
      "$type": "shadow",
      "$value": {
        "color": {
          "colorSpace": "oklch",
          "components": [
            0.3,
            0.006,
            157
          ],
          "alpha": 0.1
        },
        "offsetX": {
          "value": 0,
          "unit": "px"
        },
        "offsetY": {
          "value": 4,
          "unit": "px"
        },
        "blur": {
          "value": 12,
          "unit": "px"
        },
        "spread": {
          "value": 0,
          "unit": "px"
        }
      },
      "$extensions": {
        "kor-travel-common": {
          "dark": {
            "color": {
              "colorSpace": "oklch",
              "components": [
                0.1,
                0.006,
                157
              ],
              "alpha": 0.32
            },
            "offsetX": {
              "value": 0,
              "unit": "px"
            },
            "offsetY": {
              "value": 4,
              "unit": "px"
            },
            "blur": {
              "value": 12,
              "unit": "px"
            },
            "spread": {
              "value": 0,
              "unit": "px"
            }
          }
        }
      }
    },
    "modal": {
      "$type": "shadow",
      "$value": {
        "color": {
          "colorSpace": "oklch",
          "components": [
            0.3,
            0.006,
            157
          ],
          "alpha": 0.14
        },
        "offsetX": {
          "value": 0,
          "unit": "px"
        },
        "offsetY": {
          "value": 8,
          "unit": "px"
        },
        "blur": {
          "value": 24,
          "unit": "px"
        },
        "spread": {
          "value": 0,
          "unit": "px"
        }
      },
      "$extensions": {
        "kor-travel-common": {
          "dark": {
            "color": {
              "colorSpace": "oklch",
              "components": [
                0.1,
                0.006,
                157
              ],
              "alpha": 0.4
            },
            "offsetX": {
              "value": 0,
              "unit": "px"
            },
            "offsetY": {
              "value": 8,
              "unit": "px"
            },
            "blur": {
              "value": 24,
              "unit": "px"
            },
            "spread": {
              "value": 0,
              "unit": "px"
            }
          }
        }
      }
    }
  },
  "z": {
    "nav": {
      "$type": "number",
      "$value": 30,
      "$extensions": {
        "kor-travel-common": {
          "dark": 30
        }
      }
    },
    "panel": {
      "$type": "number",
      "$value": 40,
      "$extensions": {
        "kor-travel-common": {
          "dark": 40
        }
      }
    },
    "overlay": {
      "$type": "number",
      "$value": 50,
      "$extensions": {
        "kor-travel-common": {
          "dark": 50
        }
      }
    },
    "modal": {
      "$type": "number",
      "$value": 60,
      "$extensions": {
        "kor-travel-common": {
          "dark": 60
        }
      }
    },
    "toast": {
      "$type": "number",
      "$value": 70,
      "$extensions": {
        "kor-travel-common": {
          "dark": 70
        }
      }
    }
  },
  "font": {
    "sans": {
      "$type": "fontFamily",
      "$value": [
        "Pretendard Variable",
        "Pretendard",
        "Noto Sans KR",
        "Apple SD Gothic Neo",
        "system-ui",
        "sans-serif"
      ],
      "$extensions": {
        "kor-travel-common": {
          "dark": [
            "Pretendard Variable",
            "Pretendard",
            "Noto Sans KR",
            "Apple SD Gothic Neo",
            "system-ui",
            "sans-serif"
          ]
        }
      }
    },
    "mono": {
      "$type": "fontFamily",
      "$value": [
        "ui-monospace",
        "SF Mono",
        "Menlo",
        "Consolas",
        "monospace"
      ],
      "$extensions": {
        "kor-travel-common": {
          "dark": [
            "ui-monospace",
            "SF Mono",
            "Menlo",
            "Consolas",
            "monospace"
          ]
        }
      }
    }
  }
} as const;
export const tokenValues = {
  "--kt-surface-page": "oklch(97.8% 0.003 128)",
  "--kt-surface-subtle": "oklch(96.7% 0.006 138)",
  "--kt-surface-muted": "oklch(92.5% 0.01 141)",
  "--kt-surface-card": "oklch(99.2% 0.002 140)",
  "--kt-text-primary": "oklch(30% 0.006 157)",
  "--kt-text-secondary": "oklch(48% 0.012 159)",
  "--kt-text-tertiary": "oklch(54% 0.012 154)",
  "--kt-text-disabled": "oklch(79% 0.012 154)",
  "--kt-text-strong": "var(--kt-text-primary)",
  "--kt-icon": "var(--kt-text-tertiary)",
  "--kt-border": "var(--kt-surface-muted)",
  "--kt-control-line": "oklch(61% 0.012 145)",
  "--kt-brand": "oklch(51.4% 0.081 169)",
  "--kt-brand-hover": "oklch(46% 0.085 169)",
  "--kt-brand-tint": "oklch(95.2% 0.013 172)",
  "--kt-brand-foreground": "oklch(99% 0.002 140)",
  "--kt-focus": "oklch(45% 0.09 169)",
  "--kt-success": "oklch(46.9% 0.087 149)",
  "--kt-success-tint": "oklch(95% 0.03 150)",
  "--kt-warning": "oklch(50.9% 0.103 71)",
  "--kt-warning-tint": "oklch(96% 0.035 80)",
  "--kt-info": "oklch(50% 0.16 258)",
  "--kt-info-tint": "oklch(95.5% 0.025 255)",
  "--kt-destructive": "oklch(51.4% 0.167 27)",
  "--kt-destructive-tint": "oklch(96% 0.03 25)",
  "--kt-overlay": "oklch(30% 0.006 157 / 0.45)",
  "--kt-map-place-size": "33px",
  "--kt-map-place-icon-size": "19.5px",
  "--kt-map-transport-size": "36px",
  "--kt-map-transport-icon-size": "21px",
  "--kt-map-cluster-size": "44px",
  "--kt-map-cluster-font-max": "13px",
  "--kt-map-cluster-text-inset": "1px",
  "--kt-marker-p-01": "#E53935",
  "--kt-marker-p-01-label": "#000000",
  "--kt-marker-p-02": "#FB8C00",
  "--kt-marker-p-02-label": "#000000",
  "--kt-marker-p-03": "#FDD835",
  "--kt-marker-p-03-label": "#222222",
  "--kt-marker-p-04": "#7CB342",
  "--kt-marker-p-04-label": "#000000",
  "--kt-marker-p-05": "#43A047",
  "--kt-marker-p-05-label": "#000000",
  "--kt-marker-p-06": "#00897B",
  "--kt-marker-p-06-label": "#000000",
  "--kt-marker-p-07": "#00ACC1",
  "--kt-marker-p-07-label": "#000000",
  "--kt-marker-p-08": "#1E88E5",
  "--kt-marker-p-08-label": "#000000",
  "--kt-marker-p-09": "#3949AB",
  "--kt-marker-p-09-label": "#FFFFFF",
  "--kt-marker-p-10": "#8E24AA",
  "--kt-marker-p-10-label": "#FFFFFF",
  "--kt-marker-p-11": "#D81B60",
  "--kt-marker-p-11-label": "#FFFFFF",
  "--kt-marker-p-12": "#6D4C41",
  "--kt-marker-p-12-label": "#FFFFFF",
  "--kt-marker-p-13": "#757575",
  "--kt-marker-p-13-label": "#FFFFFF",
  "--kt-marker-p-14": "#212121",
  "--kt-marker-p-14-label": "#FFFFFF",
  "--kt-marker-p-15": "#F4511E",
  "--kt-marker-p-15-label": "#000000",
  "--kt-marker-p-16": "#039BE5",
  "--kt-marker-p-16-label": "#000000",
  "--kt-radius-control": "0.375rem",
  "--kt-radius-panel": "0.5rem",
  "--kt-control-h": "2.25rem",
  "--kt-control-h-sm": "1.875rem",
  "--kt-rail": "22rem",
  "--kt-duration-fast": "100ms",
  "--kt-duration-base": "150ms",
  "--kt-ease-out": "cubic-bezier(0.16, 1, 0.3, 1)",
  "--kt-ease-in": "cubic-bezier(0.7, 0, 0.84, 0)",
  "--kt-shadow-elevated": "0 4px 12px oklch(30% 0.006 157 / 0.1)",
  "--kt-shadow-modal": "0 8px 24px oklch(30% 0.006 157 / 0.14)",
  "--kt-z-nav": "30",
  "--kt-z-panel": "40",
  "--kt-z-overlay": "50",
  "--kt-z-modal": "60",
  "--kt-z-toast": "70",
  "--kt-font-sans": "\"Pretendard Variable\", Pretendard, \"Noto Sans KR\", \"Apple SD Gothic Neo\", system-ui, sans-serif",
  "--kt-font-mono": "ui-monospace, \"SF Mono\", Menlo, Consolas, monospace"
} as const;
export type TokenName = keyof typeof tokenValues;
